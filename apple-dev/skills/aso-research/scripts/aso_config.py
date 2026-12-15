"""Optional user-local key locations. Never serialize credentials or source shell files."""
import argparse
import json
import os
from pathlib import Path
import re
import sys

CONFIG = Path.home() / '.config/indie-toolkit/aso.json'


def save(values, path=CONFIG):
    if not values or set(values) - {'ads_dir', 'asc_individual', 'asc_team'}:
        raise ValueError("invalid path fields")
    if 'asc_team' in values and 'asc_individual' in values:
        raise ValueError("choose one ASC identity")
    paths = {}
    for field, value in values.items():
        p = Path(value).expanduser().resolve(strict=True)
        if not (p.is_dir() if field == 'ads_dir' else p.is_file() and p.suffix == '.p8'):
            raise ValueError("expected Ads directory or ASC p8")
        paths[field] = str(p)
    path.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
    with os.fdopen(os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600), 'w') as f:
        json.dump(paths, f, indent=2)


def configure(service, path=CONFIG):
    if service == 'ads' and any(os.getenv(k) for k in ('APPLE_ADS_ACCESS_TOKEN','APPLE_ADS_KEY_DIR')):
        return
    if service == 'asc' and any(os.getenv(k) for k in ('ASC_KEY_PATH','ASC_KEY_DIRS','ASC_KEY_ID','ASC_KEY_TYPE','ASC_ISSUER_ID')):
        return
    if not path.exists():
        return
    if path.is_symlink() or path.stat().st_uid != os.getuid() or path.stat().st_mode & 0o077:
        raise ValueError("require private owner config")
    data = json.loads(path.read_text())
    if service == 'ads':
        if data.get('ads_dir'):
            os.environ['APPLE_ADS_KEY_DIR'] = data['ads_dir']
        return
    keys = [k for k in ('individual','team') if data.get('asc_'+k)]
    if keys:
        if len(keys) != 1:
            raise ValueError("ambiguous ASC identity")
        key = Path(data['asc_'+keys[0]])
        kid = key.stem.split('_')[-1]
        if not key.is_file() or key.suffix != '.p8' or not re.fullmatch('[A-Za-z0-9]+', kid):
            raise ValueError("use explicit ASC environment")
        os.environ.update(ASC_KEY_TYPE=keys[0], ASC_KEY_ID=kid, ASC_KEY_PATH=str(key))


def analytics(app, bundle):
    configure('asc')
    sys.path.insert(0, str(Path(__file__).resolve().parents[2] / 'asc-listing/scripts'))
    import asc_readback as asc
    base = f'/v1/apps/{int(app)}'
    if asc.get(base+'?fields[apps]=bundleId')['data']['attributes']['bundleId'] != bundle:
        raise ValueError("bundle mismatch")
    response = asc.get(base+'/analyticsReportRequests')
    return dict(accessTypes=[r['attributes']['accessType'] for r in response['data']],
                more=bool(response.get('links', {}).get('next')))


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest='command', required=True)
    init = commands.add_parser('init')
    init.add_argument('--ads-dir')
    group = init.add_mutually_exclusive_group()
    group.add_argument('--asc-individual')
    group.add_argument('--asc-team')
    check = commands.add_parser('analytics')
    check.add_argument('app', type=int)
    check.add_argument('bundle')
    args = vars(parser.parse_args())
    if args.pop('command') == 'init':
        save({k:v for k,v in args.items() if v})
    else:
        print(json.dumps(analytics(**args)))
