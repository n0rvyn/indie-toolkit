"""Offline editor handoff for a # title, ## headings and paragraphs, lists and links."""
import argparse
from html import escape
from pathlib import Path
from market import layout
import re


LINK = re.compile(r'\[([^\]\n]+)\]\((https?://[^\s()]+)\)')


def plain(part):
    return LINK.sub(r'\1 (\2)', part.removeprefix('## '))


def blocks(parts, key):
    result = []
    for part in parts:
        heading = part.startswith('## ')
        text = escape(plain(part)).replace('\n','<br>')
        if key == 'zhihu':
            tag = 'h2' if heading else 'p'
            html = f'<{tag}>{text}</{tag}>'
        elif heading:
            html = f'<p style="margin:28px 0 14px;font-size:19px;line-height:1.5;color:#08675b"><strong>{text}</strong></p>'
        else:
            html = f'<p style="margin:0 0 18px;color:#292929;font-size:16px;line-height:1.85;letter-spacing:0.5px">{text}</p>'
        result.append(html)
    return ''.join(result)


def paragraphs(body):
    parts = re.split(r'\n\s*\n', body.strip())
    if any(re.search(r'(?m)^(?!## )[#>|\x60]|!\[.*?\]\(|\n## ', p) for p in parts):
        raise ValueError('Separate ## headings with blank lines and use paragraphs, lists and links')
    return parts


def render(post, targets, guide=''):
    title, _, body = post.strip().partition('\n')
    if not title.startswith('# ') or not title[2:].strip() or not body.strip():
        raise ValueError('Expected # title and paragraphs')
    parts = paragraphs(body)
    result = [HEAD, '<h1 id="title">'+escape(title[2:])+'</h1><button data-copy="title">复制标题</button>']
    for key in dict.fromkeys(targets):
        label = {'zhihu':'知乎', 'wechat':'微信公众号'}[key]
        result.append(f'<section id="{key}"><h2>{label}</h2><p>{escape(guide)}</p><button data-copy="title">复制标题</button> <button data-copy="{key}-body">复制富文本</button> <button data-plain="{key}-body">复制纯文本</button><article id="{key}-body">')
        result.append(blocks(parts, key))
        result.append('</article></section>')
    return ''.join(result)+SCRIPT


HEAD = """<!doctype html><html lang="zh-Hans"><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>长文排版 · 本地复制</title>
<style>body{max-width:680px;margin:auto;padding:22px;background:#f5f6ef;color:#072e2b;font:16px/1.75 sans-serif;overflow-wrap:anywhere}
h1{font-size:24px;line-height:1.45}h2{font-size:20px}article{margin:16px auto 40px;padding:20px;background:white}
section{scroll-margin-top:96px}button{margin-bottom:6px;border:1px solid #178070;border-radius:22px;background:white;color:#075c51;padding:9px 16px;font-size:15px;cursor:pointer}
button:hover{background:#073d37;color:white}output{position:sticky;top:0;display:block;background:#073d37;color:white;padding:8px 14px}</style>
<output role="status">标题单独复制。正文不含图片，粘贴后另传原图，核对小标题、段落与网址。</output>"""
SCRIPT = """
<script>
const statusLine=document.querySelector('output')
for(const button of document.querySelectorAll('button'))button.onclick=async()=>{
 const el=document.getElementById(button.dataset.copy||button.dataset.plain)
 const plain=el.tagName==='ARTICLE'?Array.from(el.children,p=>p.innerText).join('\\n\\n'):el.innerText
 const rich=el.tagName==='ARTICLE'&&button.dataset.copy
 try{
   if(rich)await navigator.clipboard.write([new ClipboardItem({
    'text/html':new Blob([el.innerHTML],{type:'text/html'}),
    'text/plain':new Blob([plain],{type:'text/plain'})
   })])
   else await navigator.clipboard.writeText(plain)
   statusLine.textContent=(el.closest('section')?.querySelector('h2').textContent||'标题')+' · 已复制'+(rich?'富文本':'纯文本')
 }catch{
   const range=document.createRange()
   range.selectNodeContents(el)
   getSelection().removeAllRanges()
   getSelection().addRange(range)
   statusLine.textContent='未写入剪贴板。已选中，请手动复制，需要纯文本时用无格式粘贴。'
 }
}
</script></html>"""


if __name__ == '__main__':
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--guide', default='', help='Image placement instructions outside the clipboard body')
    p.add_argument('post', type=Path)
    p.add_argument('targets', nargs='+', choices=['zhihu','wechat'])
    a = p.parse_args()
    guide = a.guide
    if a.post.name == 'post.md':
        saved = layout(a.post.parent)['guide']
        guide = '\n\n'.join(dict.fromkeys(t for t in (saved, guide) if t))
    print(render(a.post.read_text(encoding='utf8'), a.targets, guide))
