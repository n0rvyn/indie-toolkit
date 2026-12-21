"""Offline campaign operations. No account credentials or network access."""
import argparse
from datetime import date, datetime, timezone
import hashlib
import json
import math
from pathlib import Path
import re
import sys
from urllib.parse import urlsplit

KB = Path(__file__).resolve().parents[1] / 'knowledge'
FIELDS = 'id name markets audience assets tone policy login api chrome xctest feedback checked source'.split()
COUNTS = 'views clicks saves replies downloads likes shares'.split()


def require(condition, message):
    if not condition:
        raise ValueError(message)


def read(path):
    return json.loads(Path(path).read_text(encoding='utf8'))


def save(path, obj):
    with path.open('x', encoding='utf8') as f:
        json.dump(obj, f, indent=2, ensure_ascii=False, allow_nan=False)
        f.write('\n')


def url(s):
    if not isinstance(s, str) or re.search(r'[\s\x00-\x1f\x7f\\]', s):
        return False
    try:
        parsed = urlsplit(s)
        return bool(parsed.scheme == 'https' and parsed.hostname and parsed.username is None
                    and parsed.password is None and parsed.port != 0)
    except ValueError:
        return False


def registry():
    records = {}
    for row in (KB / 'platforms.md').read_text(encoding='utf8').splitlines():
        if not row.startswith('|') or row.startswith(('|id|', '|---')):
            continue
        cells = [s.strip() for s in row.strip('|').split('|')]
        require(len(cells) == len(FIELDS) and all(cells), row)
        item = dict(zip(FIELDS, cells))
        key = item['id']
        require(re.fullmatch('[a-z0-9-]+', key) and key not in records, key)
        require(url(item['source']), key)
        stamp = item['checked']
        if stamp != '待查':
            require(date.fromisoformat(stamp) <= date.today(), stamp)
        records[key] = item
    categories = read(KB / 'categories.json')
    require(records and categories, 'empty registry')
    for cat, order in categories.items():
        keys = order.split()
        require(keys and len(keys) == len(set(keys)) and set(keys) <= records.keys(), cat)
    return records, categories


def due(item, days):
    return days is None or item['checked'] == '待查' or (date.today() - date.fromisoformat(item['checked'])).days >= days


def rank(b, n, days, adjustments=None):
    records, categories = registry()
    for k in 'app category region language price audience problem proof source'.split():
        require(isinstance(b.get(k), str) and b[k].strip(), k)
    region = b['region']
    require(isinstance(b.get('available'), list) and region in b['available'], 'unavailable storefront')
    require(b['category'] in categories and n > 0 and (days is None or days > 0), 'category, top or days')
    order = categories[b['category']].split()
    preferred = b.get('prefer', [])
    require(isinstance(preferred, list) and len(set(preferred)) == len(preferred)
            and set(preferred) <= records.keys(), 'invalid preference')
    if preferred:
        require(b.get('rationale','').strip(), 'explain app fit')
        order = preferred + [k for k in order if k not in preferred]
    if 'only' in b:
        only = b['only']
        require(isinstance(only, list) and len(only) == len(set(only)) and set(only) <= records.keys(), 'unknown target')
        order += [k for k in only if k not in order]
    require(isinstance(b.get('exclude', []), list), 'invalid exclusions')
    excluded = set(b.get('exclude', []))
    require(excluded <= records.keys(), 'unknown exclusion')
    eligible, skipped = [], {}
    for key in order:
        markets = records[key]['markets'].split()
        if 'only' in b and key not in b['only']:
            skipped[key] = 'outside selected targets'
        elif not b['language'].lower().startswith('zh') and '*' not in markets and set(markets) <= {'CN','HK','TW'}:
            skipped[key] = 'requires Chinese creative'
        elif key in excluded:
            skipped[key] = 'excluded in brief'
        elif '*' not in markets and region not in markets:
            skipped[key] = 'outside suggested market'
        else:
            eligible.append(key)
    changes = {}
    for edit in adjustments or []:
        for k in ('category', 'region', 'language'):
            require(edit[k] == b[k], 'review scope mismatch')
        key = edit['id']
        require(key in order and key not in changes and type(edit['move']) is int, 'invalid move')
        require(all(edit[k].strip() for k in ('reason', 'evidence', 'reviewer', 'guidance')), 'review incomplete')
        changes[key] = edit
    for key, edit in changes.items():
        if key in eligible:
            destination = max(0, eligible.index(key) - edit['move'])
            eligible.remove(key)
            eligible.insert(destination, key)
    require(eligible, 'no eligible channels')
    targets = [dict(records[k], review_due=due(records[k], days), initial_rank=order.index(k)+1,
                    review=changes.get(k), tested='未测') for k in eligible[:n]]
    return dict(brief=b, targets=targets, remaining=eligible[n:], skipped=skipped,
                requested=n, created=date.today().isoformat())


def prepare(folder, plan):
    folder.mkdir(parents=True, exist_ok=False)
    save(folder / 'campaign.json', plan)
    b = plan['brief']
    for t in plan['targets']:
        path = folder / t['id']
        path.mkdir()
        lines = [f"# {b['app']} · {t['name']} · {b['language']}", '',
                 b['problem'], b['proof'], b['source'], b['price'], b['audience'], '']
        lines += [f'- {k} · {t[k]}' for k in FIELDS[3:] + ['review_due','tested']]
        if t['review']:
            lines.append(t['review']['guidance'])
        lines += ['', '## 制作与验收', '- [ ] 核对当前规则、授权与价格',
                  '- [ ] 依据事实制作 post.md 和媒体，检查隐私与权利',
                  '- [ ] 确认链接、署名、目标账号及最终预览']
        (path/'brief.md').write_text('\n'.join(lines)+'\n', encoding='utf8')
        save(path/'sample.json', dict.fromkeys(COUNTS + ['proceeds','currency','minutes',
                                                         'window','source','feedback','format']))


def target(folder, key):
    plan = read(folder/'campaign.json')
    require(key in registry()[0] and any(t['id'] == key for t in plan['targets']), 'unknown target')
    path = folder/key
    require(not path.is_symlink() and path.is_dir(), 'invalid target folder')
    return path


def layout(path):
    config = path/'handoff.json'
    require(not config.is_symlink(), 'symlink')
    data = read(config) if config.exists() else {}
    require(isinstance(data, dict), 'invalid handoff')
    media = path/'media'
    require(not media.is_symlink(), 'symlink')
    names = []
    for file in media.rglob('*'):
        require(not file.is_symlink(), 'symlink')
        if file.is_file():
            names.append(str(file.relative_to(media)))
    names.sort()
    order = data.get('order', names)
    require(isinstance(order, list) and all(isinstance(n, str) for n in order)
            and sorted(order) == names, 'Media list changed')
    cuts = data.get('after', [])
    require(isinstance(cuts, list) and all(type(n) is int and n > 0 for n in cuts)
            and cuts == sorted(set(cuts)), 'Check paragraph boundaries')
    instructions = path/'handoff.md'
    require(not instructions.is_symlink(), 'symlink')
    notes = instructions.read_text(encoding='utf8').strip() if instructions.exists() else ''
    guide = data.get('guide', '')
    require(isinstance(guide, str), 'invalid guide')
    return dict(order=order, after=cuts, guide='\n\n'.join(dict.fromkeys(
        text for text in (notes, guide.strip()) if text)))


def digest(path):
    post = path/'post.md'
    require(not post.is_symlink() and post.read_text(encoding='utf8').strip(), 'missing post')
    spec = layout(path)
    h = hashlib.sha256()
    for file in [post, *sorted(path/'media'/name for name in spec['order'])]:
        require(not file.is_symlink() and not (path/'media').is_symlink(), 'symlink')
        if file.is_file():
            h.update(json.dumps([str(file.relative_to(path)), file.stat().st_size]).encode())
            with file.open('rb') as f:
                for chunk in iter(lambda: f.read(65536), b''):
                    h.update(chunk)
    # Preserve historical fingerprints for the default layout.
    if spec['order'] != sorted(spec['order']) or spec['after']:
        h.update(json.dumps(['layout-v1', spec['order'], spec['after']]).encode())
    return h.hexdigest()


def receipt(path, link, account, fingerprint, article_id=None):
    require(url(link) and account.strip() and fingerprint == digest(path), 'check URL, account and content')
    save(path/'receipt.json', dict(url=link, article_id=article_id, account=account, digest=fingerprint,
                                   recorded=datetime.now(timezone.utc).isoformat()))


def measure(path, s):
    post = read(path/'receipt.json')
    require(post['digest'] == digest(path), 'post changed')
    s = dict({'likes': None, 'shares': None}, **s)
    for k in COUNTS + ['minutes', 'proceeds']:
        v = s[k]
        require(v is None or (type(v) in (int,float) and math.isfinite(v)
                and (k == 'proceeds' or v >= 0) and (k not in COUNTS or type(v) is int)), k)
    require(s['proceeds'] is None or re.fullmatch('[A-Z]{3}', s['currency'] or ''), 'currency')
    require(all(isinstance(s[k], str) and s[k].strip() for k in ['source','window','format']), 'sample provenance')
    require(s['feedback'] is None or isinstance(s['feedback'], str), 'feedback')
    key = hashlib.sha256(s['window'].encode()).hexdigest()[:20]
    save(path/f'observation-{key}.json', dict(s, post=post['url'], recorded=datetime.now(timezone.utc).isoformat()))


def report(folder):
    rows = []
    for t in read(folder/'campaign.json')['targets']:
        path = target(folder,t['id'])
        for f in sorted(path.glob('observation-*.json')):
            s = dict({'likes': None, 'shares': None}, **read(f))
            for a,b in [('clicks','views'),('downloads','clicks'),('proceeds','minutes')]:
                s[a+'_per_'+b] = s[a]/s[b] if s[b] and s[a] is not None else None
            rows.append(dict(s, id=t['id'], evidence=str(f)))
    return rows


def main():
    parser = argparse.ArgumentParser()
    sub = parser.add_subparsers(dest='cmd', required=True)
    sub.add_parser('check')
    for name in ('refresh','plan','preview','record','observe','report'):
        p = sub.add_parser(name)
        if name in ('refresh','plan'):
            interval = p.add_mutually_exclusive_group(required=True)
            interval.add_argument('--days',type=int)
            interval.add_argument('--all',action='store_true')
        if name != 'refresh':
            p.add_argument('folder', type=Path)
        if name == 'plan':
            p.add_argument('brief')
            p.add_argument('--top',type=int,required=True)
            p.add_argument('--reviews')
        if name in ('preview','record','observe'):
            p.add_argument('channel')
        if name == 'record':
            for arg in ['url','account','digest']:
                p.add_argument(arg)
        if name == 'observe':
            p.add_argument('sample')
    a = parser.parse_args()
    records,cats = registry()
    if a.cmd == 'check':
        result = dict(platforms=len(records),categories=list(cats))
    elif a.cmd == 'refresh':
        require(a.days is None or a.days > 0, 'days')
        result = [r for r in records.values() if due(r,a.days)]
    elif a.cmd == 'plan':
        result = rank(read(a.brief),a.top,a.days,read(a.reviews) if a.reviews else None)
        prepare(a.folder,result)
    elif a.cmd == 'report':
        result = report(a.folder)
    else:
        path = target(a.folder,a.channel)
        if a.cmd == 'preview':
            spec = layout(path)
            result = dict(digest=digest(path), handoff=spec, post=(path/'post.md').read_text(encoding='utf8'),
                          media=[str(path/'media'/name) for name in spec['order']])
        elif a.cmd == 'record':
            receipt(path,a.url,a.account,a.digest)
            result = read(path/'receipt.json')
        else:
            measure(path,read(a.sample))
            result = report(a.folder)
    print(json.dumps(result,ensure_ascii=False,indent=2))


if __name__ == '__main__':
    try:
        main()
    except (OSError, ValueError, KeyError, TypeError) as error:
        sys.exit(f'Campaign error: {error}')
