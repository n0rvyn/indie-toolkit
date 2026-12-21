"""Local preferences only. Never authorize an action or open a credential store."""
import argparse
import json
import os
from pathlib import Path
import re
import tempfile


def validate(data):
    if set(data) != {'version', 'directory', 'audio', 'engine', 'voice', 'delivery'} or data['version'] != 1:
        raise ValueError('Unexpected preferences schema')
    if data['audio'] not in ('off', 'defer', 'record', 'tts', 'clone') or data['delivery'] not in (None, 'manual', 'draft', 'authorized'):
        raise ValueError('Unknown mode')
    if not Path(data['directory']).is_absolute():
        raise ValueError('Use an absolute campaign directory')
    for key in ('voice', 'engine'):
        value = data[key]
        if not re.fullmatch(r'[\w. -]{1,80}', value) or value != value.strip():
            raise ValueError('Use a short local alias')
        if (data['audio'] in ('tts', 'clone')) != (value != '-'):
            raise ValueError('Specify engine and voice only for speech synthesis')
    return data


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('action', choices=['show', 'init', 'update'])
    for key in ('audio', 'directory', 'delivery', 'engine', 'voice'):
        parser.add_argument('--' + key)
    arguments = vars(parser.parse_args())
    action = arguments.pop('action')
    changes = {k: v for k, v in arguments.items() if v is not None}
    base = Path(os.environ.get('XDG_CONFIG_HOME') or Path.home()/'.config')
    if not base.is_absolute():
        parser.error('Use an absolute XDG_CONFIG_HOME')
    folder = base/'app-marketing'
    path = folder/'preferences.json'
    if folder.is_symlink() or path.is_symlink():
        parser.error('Unexpected symlink')
    current = validate(json.loads(path.read_text(encoding='utf8'))) if path.exists() else None
    if action == 'show':
        if changes:
            parser.error('show is read only')
        print(json.dumps(current, ensure_ascii=False))
        return
    if (action == 'init') != (current is None):
        parser.error('Use init once, then update')
    data = dict(current or dict(version=1, delivery=None, audio='defer', engine='-', voice='-'))
    data.update(changes)
    if data.get('audio') in ('off', 'record', 'defer') and not changes.keys() & {'engine', 'voice'}:
        data.update(engine='-', voice='-')
    validate(data)
    folder.mkdir(mode=0o700, parents=True, exist_ok=True)
    with tempfile.NamedTemporaryFile(dir=folder, delete=False, mode='w', encoding='utf8') as f:
        temp = Path(f.name)
        json.dump(data, f, ensure_ascii=False, indent=2)
    try:
        if action == 'init':
            os.link(temp, path)
        else:
            os.replace(temp, path)
    finally:
        temp.unlink(missing_ok=True)
    print(path)


if __name__ == '__main__':
    try:
        main()
    except (ValueError, TypeError, OSError) as exc:
        raise SystemExit(str(exc))
