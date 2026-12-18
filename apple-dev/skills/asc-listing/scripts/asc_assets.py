"""Check, append or verify reviewed iOS screenshots and creative images."""
import argparse
import hashlib
import json
import urllib.parse
from pathlib import Path

import asc_manage as m

SLOTS = {
    'iphone': (m.SCREENSHOT, 'IPHONE_DYNAMIC_ISLAND_LARGE_PROFILE'),
    'iphone-medium': (m.SCREENSHOT, 'IPHONE_DYNAMIC_ISLAND_MEDIUM_PROFILE'),
    'duo': (m.SCREENSHOT, 'IPHONE_DUO_PROFILE'),
    'ipad': (m.SCREENSHOT, 'IPAD_13_PROFILE'),
    'header': ('PRODUCT_PAGE_HEADER_ASSET', 'DEFAULT_PROFILE'),
    'search': ('APP_STORE_SEARCH_RESULTS_ASSET', 'DEFAULT_PROFILE'),
}
PLACED = {'ACTIVE', 'PARENT_PREPARE_FOR_SUBMISSION'}


def rules(rows, slot):
    kind, group = SLOTS[slot]
    category = m.IMAGE_CATEGORY if kind == m.SCREENSHOT else 'CREATIVE_ASSETS'
    ids, limits, specs = set(), set(), {}
    for row in rows:
        meta = row['attributes']
        specs.update((x['specId'], x) for x in meta['imageSpecs'])
        for entry in meta['placementTypes']:
            if entry['placementTypeId'] == kind and category in entry['acceptsAssetCategories']:
                for link in entry['specMappings']:
                    if link['placementGroupId'] == group:
                        ids.update(link['specs'])
        for feature in meta['features']:
            if feature['featureId'] == 'APP_STORE_VERSIONS':
                for policy in feature['placementPolicies']:
                    if policy['placementType'] == kind:
                        limits.update(x['maxCount'] for x in policy['groupLimits'] if group in x['groupIds'])
    # Creative mappings include both video and still-image IDs.
    ids.intersection_update(specs)
    if not ids or len(limits) != 1:
        raise ValueError('Missing or ambiguous asset policy for '+slot)
    return category, limits.pop(), [specs[i] for i in ids]


def inspect(path, specs):
    info = m.probe_image(path)
    data = path.read_bytes()
    w, h = info['width'], info['height']
    mime = {'PNG':'image/png', 'JPEG':'image/jpeg'}[info['format']]
    allowed = []
    for spec in specs:
        dims = spec['dimensions']
        if not (dims['minWidth'] <= w <= dims['maxWidth'] and dims['minHeight'] <= h <= dims['maxHeight']):
            continue
        if dims['minWidth'] != dims['maxWidth'] or dims['minHeight'] != dims['maxHeight']:
            x, y = map(int, spec['aspectRatio'].split(':'))
            if w*y != h*x:
                continue
        if (mime in spec['mimeTypes'] and path.suffix.lower() in spec['fileExtensions']
                and len(data) <= spec['maxFileSize'] and info['has_alpha'] is False):
            allowed.append(spec['specId'])
    if not allowed:
        raise ValueError('Unsupported image for this slot: '+path.name)
    return dict(file_name=path.name, path=str(path), size=len(data), dimensions=sorted((w,h)), allowed=sorted(allowed),
                sha256=hashlib.sha256(data).hexdigest())


def read_slot(api, local_id, slot):
    kind, group = SLOTS[slot]
    query = urllib.parse.urlencode({'include':'image','sort':'placementGroupPosition',
                                    'filter[placementGroup]':group, 'limit':200})
    rows = api.all('/v1/appStoreVersionLocalizations/'+local_id+'/placements?'+query)
    result = []
    for row in rows:
        attrs = row['attributes']
        if (attrs['placementType'], attrs['placementGroup']) != (kind, group):
            continue
        link = row['relationships']['image']['data']
        if not link:
            raise ValueError('Existing non-image placement, preserve it')
        asset = api.request('GET','/v1/appAssetLibraryImages/'+link['id'])['data']['attributes']
        result.append(dict(id=row['id'], image_id=link['id'], state=attrs['state'],
                           image={k:asset[k] for k in ('fileName','fileSize','referenceName',
                                                      'specId','category','state')}))
    return result


def check_prefix(rows, images, category):
    if len(rows) > len(images):
        raise ValueError('Additional existing placements, no replacement allowed')
    for row, expected in zip(rows, images):
        asset = row['image']
        if (row['state'] not in PLACED or asset['state'] not in m.READY_IMAGE_STATES
                or asset['category'] != category or asset['specId'] not in expected['allowed']
                or not m.same_image(asset, expected)):
            raise ValueError('Existing placement differs or is pending. Preserve and inspect.')


def require_coverage(locales, jobs, target):
    """Editorial coverage for full iOS artwork jobs, independent of Apple submission minima."""
    required = {'header', 'search'}
    if target in ('iphone', 'both'):
        required.update(('iphone', 'iphone-medium', 'duo'))
    if target in ('ipad', 'both'):
        required.add('ipad')
    if target not in ('iphone', 'ipad', 'both'):
        raise ValueError('Unknown full listing target')
    gaps = []
    for locale in locales:
        for slot in sorted(required):
            if (locale, slot) not in jobs:
                gaps.append(locale+'/'+slot)
            elif slot == 'duo':
                images = jobs[locale, slot][2]
                sizes = {tuple(im['dimensions']) for im in images}
                for size, panel in [((1398,2034),'outer'), ((2007,2853),'inner')]:
                    if size not in sizes:
                        gaps.append(locale+'/duo/'+panel)
    if gaps:
        raise ValueError('Incomplete full listing: '+', '.join(gaps))


def process(api, manifest, base, mode, record, *, full_listing=None):
    if set(manifest) != {'scope','assets'} or not manifest['assets']:
        raise ValueError('Expected scope and nonempty assets')
    scope = manifest['scope']
    if (set(scope) != {'platform','locales','app_id','bundle_id','version'} or scope['platform'] != 'IOS'
            or not scope['locales'] or len(scope['locales']) != len(set(scope['locales']))):
        raise ValueError('An exact IOS scope is required')
    if mode not in ('check','apply','readback'):
        raise ValueError('Unknown operation')
    before = m.snapshot(api, scope)
    catalog = api.all('/v1/appAssetLibraryRefData?filter%5Bfeatures%5D=APP_STORE_VERSIONS')
    jobs = {}
    for item in manifest['assets']:
        if (set(item) != {'locale','slot','paths','approved'} or item['approved'] is not True
                or not isinstance(item['paths'], list) or not item['paths']):
            raise ValueError('Each slot requires reviewed, ordered paths')
        locale, slot = item['locale'], item['slot']
        if locale not in scope['locales'] or slot not in SLOTS or (locale, slot) in jobs:
            raise ValueError('Invalid locale, slot or duplicate group')
        target = before['locales'][locale]
        if not target['version'] or not target['info']:
            raise ValueError('Finish both localization records before placing media')
        category, limit, specs = rules(catalog, slot)
        images = [inspect((base/p).resolve(), specs) for p in item['paths']]
        if len(images) > limit or len({i['sha256'] for i in images}) != len(images):
            raise ValueError('Duplicate image or too many images')
        local_id = target['version']['id']
        existing = read_slot(api, local_id, slot)
        check_prefix(existing, images, category)
        jobs[locale,slot] = (local_id, category, images, existing)
    if full_listing:
        require_coverage(scope['locales'], jobs, full_listing)
        record(dict(coverage=full_listing, locales=scope['locales']))
    for (locale, slot), (local_id, category, images, existing) in jobs.items():
        remaining = images[len(existing):]
        record(dict(locale=locale, slot=slot, existing=len(existing),
                    pending=[i['file_name'] for i in remaining]))
        if mode == 'apply' and remaining:
            library = api.request('GET','/v1/apps/'+scope['app_id']+'/assetLibrary')['data']['id']
            ids = [m.upload_image(api, library, im, record, category=category) for im in remaining]
            m.wait_for_images(api, {key:im['allowed'] for key,im in zip(ids,remaining)})
            if m.snapshot(api, scope) != before or read_slot(api, local_id, slot) != existing:
                raise ValueError('Draft or placements changed during transfer')
            kind, group = SLOTS[slot]
            for image_id in ids:
                payload = dict(type='appAssetLibraryPlacements',
                               attributes=dict(placementType=kind, placementGroup=group),
                               relationships=dict(appStoreVersionLocalization=m.linkage(
                                   'appStoreVersionLocalizations', local_id),
                                   image=m.linkage('appAssetLibraryImages',image_id)))
                row = api.request('POST','/v1/appAssetLibraryPlacements',{'data':payload})['data']
                record(dict(locale=locale, slot=slot, placement_id=row['id'], image_id=image_id))
        if mode != 'check':
            actual = read_slot(api,local_id,slot)
            check_prefix(actual, images, category)
            if len(actual) != len(images) or actual[:len(existing)] != existing:
                raise ValueError('Slot incomplete or existing placement changed')
            record(dict(locale=locale, slot=slot, verified=actual))
    if mode != 'check' and m.snapshot(api, scope) != before:
        raise ValueError('Draft changed during verification')


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('mode', choices=['check','apply','readback'])
    parser.add_argument('--manifest', type=Path, required=True)
    parser.add_argument('--output', type=Path, required=True)
    parser.add_argument('--full-listing', choices=['iphone', 'ipad', 'both'],
                        help='Require complete artwork for these families in every locale')
    parser.add_argument('--authorized', action='store_true')
    args = parser.parse_args()
    if args.mode == 'apply' and not args.authorized:
        parser.error('apply requires prior user authorization and --authorized')
    manifest = json.loads(args.manifest.read_text())
    with args.output.open('x') as log:
        def record(data):
            print(json.dumps(data, ensure_ascii=False), file=log, flush=True)
        record(dict(mode=args.mode, scope=manifest['scope']))
        process(m.API(),manifest,args.manifest.resolve().parent,args.mode,record,full_listing=args.full_listing)
        record(dict(checked=True, verified=args.mode != 'check'))


if __name__ == '__main__':
    main()
