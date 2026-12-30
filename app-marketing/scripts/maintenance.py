"""Read-only campaign inventory, maintenance cadence and evidence summaries."""
import argparse
import json
from datetime import date, timedelta
from pathlib import Path

from market import read, digest, url


def inventory(root):
    posts, warnings = {}, []
    for file in sorted(root.rglob('receipt.json')):
        folder = file.parent
        if not (folder.parent/'campaign.json').is_file():
            continue
        try:
            r = read(file)
            if not url(r['url']) or r['digest'] != digest(folder):
                raise ValueError('receipt mismatch')
            key = (folder.name, r['account'], r['url'])
            row = posts.setdefault(key, dict(channel=folder.name, url=r['url'],
                digest=r['digest'], paths=[], latest=None))
            if row['digest'] != r['digest']:
                raise ValueError('conflicting receipt')
            row['paths'].append(str(folder.relative_to(root)))
            for sample in folder.glob('observation-*.json'):
                data = read(sample)
                if data['post'] != row['url']:
                    raise ValueError('wrong post')
                if row['latest'] is None or data['recorded'] > row['latest']['recorded']:
                    row['latest'] = data
        except (ValueError, OSError, KeyError, TypeError) as e:
            warnings.append(f'{folder.relative_to(root)}: {e}')
    return list(posts.values()), warnings


def gates(data, today):
    def age(key):
        if not data.get(key):
            return None
        return (today-date.fromisoformat(data[key])).days

    def check(n, needed, label):
        if n is None:
            return label+'未知'
        return label+('已达' if n >= needed else f'还差 {needed-n}')

    joined, karma = age('joined'), data.get('karma')
    history = data.get('apple')
    count = None if history is None else len({x['url'] for x in history if
        0 <= (today-date.fromisoformat(x['date'])).days < 30 and x.get('unrelated') is True})
    return [
        'r/Apple · '+check(count,5,'近30日无关参与数（估算）')+'，另查推广占比及美东周日。',
        'r/iOSApps · '+check(joined,90,'账号天数')+'，'+check(karma,300,'全站分')+
        '，'+check(age('ios_release'),30,'当前产品天数')+'。另核信任路径与分类，查当月 App Shelf。',
        'r/MacApps · '+check(joined,60,'账号天数')+'，'+check(karma,200,'全站分')+
        '，'+check(age('last_mac_attempt'),30,'距上次推广天数')+'。普通开发者跨产品计算，另核 Trust。']


def schedule(config, day):
    week = (day-date.fromisoformat(config['start'])).days//7
    if week < 0 or day.weekday() not in (0,2,4):
        raise ValueError('not scheduled')
    return dict(week=week+1, topic=config['topics'][week%len(config['topics'])],
                reserve=config['reserve'][week%len(config['reserve'])] if day.weekday()==4 else {},
                gates=gates(config.get('reddit',{}),day))


def summarize(events, day):
    """Each event is a completed or failed check, not a scheduled reminder."""
    result, inbox = {}, {}
    for e in sorted(events,key=lambda x:x['date']):
        age = (day-date.fromisoformat(e['date'])).days
        if age < 0:
            continue
        channel=e['channel']
        for issue in e.get('issues',[]):
            key=(channel,e['url'],issue['id'])
            if issue['status']=='open':
                inbox[key]=dict(issue,channel=channel,url=e['url'])
            elif issue['status']=='closed':
                inbox.pop(key,None)
        if age >= 28:
            continue
        r=result.setdefault(channel,dict(success=0,unknown=0,minutes=0,quiet=0,needs=set(),resolved=set()))
        r['minutes']+=e.get('minutes',0)
        if e.get('complete') is not True:
            r['unknown']+=1
            continue
        r['success']+=1
        r['quiet']=0 if e.get('issues') or e.get('opportunity') else r['quiet']+1
        for issue in e.get('issues',[]):
            key=(e['url'],issue['id'])
            r['needs'].add(key)
            if issue.get('resolved') is True:
                r['resolved'].add(key)
    for r in result.values():
        for field in ('needs','resolved'):
            r[field]=len(r[field])
    return result,list(inbox.values())


if __name__=='__main__':
    parser=argparse.ArgumentParser()
    parser.add_argument('root',type=Path)
    args=parser.parse_args()
    posts,warnings=inventory(args.root)
    print(json.dumps(dict(posts=posts,warnings=warnings),ensure_ascii=False,indent=2))
