"""Build a local, immutable manual handoff from final campaign posts."""
import argparse
from html import escape as esc
import json
from pathlib import Path
import re
import shutil
from urllib.parse import quote

import market
from copy_article import blocks, paragraphs, plain

ROOT = Path(__file__).resolve().parent


def button(label, field, rich=False):
    kind = 'rich' if rich else 'copy'
    return f'<button data-{kind}="{field}">{esc(label)}</button>'


def build(campaign, out, keys, wechat=False):
    campaign, out = campaign.resolve(), out.resolve()
    plan = market.read(campaign/'campaign.json')
    app = esc(plan['brief']['app'])
    records, _ = market.registry()
    keys = list(dict.fromkeys(keys or [t['id'] for t in plan['targets']]))
    sections, nav, manifest = [], [], {}
    out.mkdir(mode=0o700, parents=True, exist_ok=False)
    for index, key in enumerate(keys, 1):
        if key=='text' or not re.fullmatch('[a-z0-9_-]+',key):
            raise ValueError(key)
        folder = market.target(campaign, key)
        data = market.layout(folder)
        status = '待手发'
        if (folder/'receipt.json').exists():
            receipt = market.read(folder/'receipt.json')
            if not market.url(receipt['url']) or market.digest(folder) != receipt['digest']:
                raise ValueError('Check receipt and current content')
            status = f'<a target="_blank" rel="noreferrer" href="{esc(receipt["url"])}">已发布 · 查看原帖 ↗</a>'
        elif any((folder/name).exists() for name in ['attempt.json','pending.md']):
            status = '状态待核实 · 勿重发'
        name = esc(records[key]['name'])
        title, _, body = (folder/'post.md').read_text(encoding='utf8').strip().partition('\n')
        if not title.startswith('# ') or not title[2:].strip() or not body.strip():
            raise ValueError('Expected # title and body')
        title, body = title[2:].strip(), body.strip()
        tags = []
        if key == 'bili' and re.fullmatch(r'(?:#[^\s#]+\s*)+', body.splitlines()[-1]):
            body, _, line = body.rpartition('\n')
            tags = [t[1:] for t in line.split()]
            body = body.strip()
        if not body:
            raise ValueError('Missing body')
        files = folder/'media'
        order = data['order']
        dest = out/key
        dest.mkdir()
        manifest[key] = []
        previews = []
        for n, rel in enumerate(order,1):
            source = files/rel
            if source.resolve() != source.absolute() or not source.resolve().is_relative_to(files.resolve()):
                raise ValueError('Unsafe media path')
            ext = source.suffix.lower()
            if ext not in ('.png','.jpg','.jpeg','.gif','.webp','.mp4','.mov','.m4v'):
                raise ValueError('Check media type '+rel)
            filename = f'{n:02d}{ext}' if source.stem.isdigit() else f'{n:02d}-{source.name}'
            shutil.copyfile(source, dest/filename)
            manifest[key].append(filename)
            src = key+'/'+quote(filename)
            item = (f'<video controls playsinline preload="metadata" src="{src}"></video>'
                    if ext in ('.mp4','.mov','.m4v') else f'<a href="{src}" target="_blank"><img src="{src}" alt="{esc(filename)}"></a>')
            previews.append(f'<figure>{item}<figcaption>{esc(filename)}</figcaption></figure>')
        if key=='bili':
            cover = next((f for f in manifest[key] if 'cover' in f.lower() and f.lower().endswith(('.jpg','.jpeg','.png','.webp'))),None)
            if cover:
                previews = [v.replace('<video controls',f'<video poster="{key}/{quote(cover)}" controls') for v in previews]
        controls = button('复制标题',key+'-title')
        guide = esc(data['guide']).replace('\n','<br>')
        extra = ''
        if key in ('zhihu','wechat'):
            parts = paragraphs(body)
            body = '\n'.join(plain(p) for p in parts)
            controls += button('复制手机正文',key+'-body')
            for kind in ([key,'wechat'] if key=='zhihu' and wechat else [key]):
                label = '知乎' if kind=='zhihu' else '公众号'
                controls += button('复制'+label+'富文本',key+'-'+kind,True)
                extra += f'<details><summary>{label}排版预览</summary><article id="{key}-{kind}">{blocks(parts,kind)}</article></details>'
            start = 0
            cuts = data.get('after',[])
            for i,cut in enumerate([*cuts,len(parts)],1):
                if type(cut) is not int or not start < cut <= len(parts):
                    raise ValueError('Check paragraph boundaries')
                if cuts:
                    chunk = '\n'.join(plain(p) for p in parts[start:cut])
                    extra += button(f'复制第 {i} 段',f'{key}-part{i}')+f'<pre hidden id="{key}-part{i}">{esc(chunk)}</pre>'
                start = cut
        else:
            controls += button('复制简介' if key=='bili' else '复制正文',key+'-body')
        if tags:
            extra = '<h3>标签 · 点击单独复制</h3>'+''.join(f'<button data-copy="{key}-tag{i}" id="{key}-tag{i}">{esc(t)}</button>' for i,t in enumerate(tags))
            controls += button('复制全部标签',key+'-tags')
            extra += f'<pre hidden id="{key}-tags">{esc(" ".join(tags))}</pre>'
        nav.append(f'<a href="#{key}">{name}</a>')
        backup = out/'text'
        backup.mkdir(exist_ok=True)
        fallback = title+'\n\n'+body+('\n\n'+' '.join(tags) if tags else '')
        (backup/(key+'.txt')).write_text(fallback,encoding='utf8')
        finder = (f'<button class="folder" data-folder="{key}">在 Finder 打开素材 ↗</button>'+button('复制目录路径',key+'-dir')
                  +f'<pre hidden id="{key}-dir">{esc(str(dest.resolve()))}</pre>') if order else ''
        sections.append(f"""<section id="{key}"><header><h2><em>{index:02}</em>{name}</h2><span>{status}</span></header>
<div class="grid"><aside>{finder}<p>{guide}</p><div class="gallery {'many' if len(previews)>2 else ''}">{''.join(previews)}</div></aside>
<div><h3 id="{key}-title">{esc(title)}</h3>{controls}<small>正文 {len(body)} 字符 · 含换行</small>
{extra}<pre id="{key}-body">{esc(body)}</pre></div></div></section>""")
    manifest['text'] = []
    template = (ROOT/'handoff.html').read_text(encoding='utf8')
    page = template.replace('@@PATH@@',esc(str(out/'text'))).replace('@@APP@@',app).replace('@@NAV@@',''.join(nav)).replace('@@SECTIONS@@',''.join(sections))
    (out/'index.html').write_text(page,encoding='utf8')
    (out/'assets.json').write_text(json.dumps(manifest,ensure_ascii=False),encoding='utf8')
    shutil.copyfile(ROOT/'finder.py',out/'finder.py')
    launcher = out/'打开发布页.command'
    launcher.write_text('#!/bin/zsh\ncd -- "${0:A:h}" || exit 1\nexec python3 -I finder.py\n',encoding='utf8')
    launcher.chmod(0o700)


if __name__ == '__main__':
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('campaign',type=Path)
    p.add_argument('out',type=Path)
    p.add_argument('keys',nargs='*')
    p.add_argument('--wechat',action='store_true')
    a=p.parse_args()
    build(a.campaign.resolve(),a.out.resolve(),a.keys,a.wechat)
