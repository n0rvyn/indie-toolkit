"""DEV text articles. Offline unless --send or --collect is provided."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import sys
from urllib.request import HTTPRedirectHandler, Request, build_opener

from market import digest, read, receipt, require, save, target, url


class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, *args):
        return None


def api(route, body=None):
    req = Request('https://dev.to/api/' + route,
                  data=json.dumps(body).encode() if body else None,
                  headers={'api-key': os.environ['DEV_API_KEY'], 'Content-Type':'application/json',
                           'Accept':'application/vnd.forem.api-v1+json', 'User-Agent':'app-marketing/0.1'})
    with build_opener(NoRedirect).open(req,timeout=30) as r:
        return json.load(r)


def run(folder, account, approved=None, collect=False):
    path = target(folder, 'dev')
    if collect:
        saved = read(path/'receipt.json')
        require(saved['account'] == account and type(saved['article_id']) is int, 'wrong account or article')
        article = api('articles/'+str(saved['article_id']))
        require(article['url'] == saved['url'] and article['user']['username'] == account, 'wrong post')
        return {k:article.get(k) for k in ('url','comments_count','public_reactions_count','page_views_count')}
    stamp = digest(path)
    text = (path/'post.md').read_text(encoding='utf8')
    require(not (path/'media').exists(), 'text-only adapter')
    title, _, body = text.partition('\n')
    require(title.startswith('# ') and title[2:].strip() and body.strip()
            and not body.lstrip().startswith('---'), 'use # title followed by Markdown')
    payload = {'article':dict(title=title[2:].strip(),body_markdown=body.strip(),published=True)}
    evidence = path/'evidence.md'
    require(not evidence.is_symlink(), 'invalid evidence path')
    notes = evidence.read_text(encoding='utf8') if evidence.exists() else ''
    token = hashlib.sha256(json.dumps([account, stamp, payload, notes]).encode()).hexdigest()
    if approved is None:
        return dict(preview=payload,account=account,evidence=notes,approval_digest=token)
    require(token == approved and not any((path/f).exists() for f in
            ('receipt.json','attempt.json','pending.md')), 'changed or already attempted')
    fields = {}
    for line in notes.splitlines():
        key, sep, value = line.partition(':')
        key = key.strip().lower()
        if sep and key in ('account', 'policy', 'cost', 'source'):
            require(key not in fields, 'ambiguous DEV evidence')
            fields[key] = value.strip()
    require(account.strip() and fields.get('account') == account
            and fields.get('policy') == 'permitted' and fields.get('cost') == 'free'
            and url(fields.get('source')), 'verify DEV eligibility')
    require(api('users/me')['username'] == account, 'wrong DEV account')
    save(path/'attempt.json', dict(account=account,digest=stamp))
    created = api('articles',payload)
    require(type(created['id']) is int, 'check DEV manually')
    save(path/'response.json',dict(article_id=created['id']))
    post = api('articles/'+str(created['id']))
    require(post['id'] == created['id'] and post['user']['username'] == account
            and post['title'] == payload['article']['title'] and post.get('published_at')
            and post['body_markdown'].strip() == body.strip()
            and post['url'].startswith('https://dev.to/'+account+'/'), 'reconcile manually')
    receipt(path,post['url'],account,stamp,article_id=post['id'])
    return read(path/'receipt.json')


if __name__ == '__main__':
    p = argparse.ArgumentParser()
    p.add_argument('folder',type=Path)
    p.add_argument('account')
    mode = p.add_mutually_exclusive_group()
    mode.add_argument('--send',metavar='APPROVAL_DIGEST')
    mode.add_argument('--collect',action='store_true')
    args = p.parse_args()
    try:
        print(json.dumps(run(args.folder,args.account,args.send,args.collect),ensure_ascii=False,indent=2))
    except (KeyError, ValueError, TypeError, OSError) as e:
        sys.exit(f'{type(e).__name__}: check credentials, input and attempt.json. Reconcile any attempt before retry.')
