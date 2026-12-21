"""Private macOS launcher. Only the handoff page and its listed files are served."""
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
import mimetypes
from pathlib import Path
import re
import secrets
import subprocess
from urllib.parse import quote
import webbrowser


def server(folder):
    root = Path(folder).resolve()
    manifest = json.loads((root/'assets.json').read_text(encoding='utf8'))
    prefix = '/' + secrets.token_urlsafe(24) + '/'
    files = {prefix:root/'index.html'}
    folders = {}
    for key, names in manifest.items():
        if not re.fullmatch('[a-z0-9_-]+', key):
            raise ValueError(key)
        folders[prefix+'finder/'+key] = root/key
        for name in names:
            if Path(name).name != name or Path(name).suffix.lower() not in ('.mp4','.m4v','.mov','.jpg','.jpeg','.webp','.png','.gif'):
                raise ValueError(name)
            files[prefix+key+'/'+quote(name)] = root/key/name

    class Handler(BaseHTTPRequestHandler):
        def log_message(self, *_):
            pass

        def allowed(self, path):
            return (self.headers.get('Host') == host and path is not None
                    and path.resolve() == path and path.is_relative_to(root))

        def do_POST(self):
            dest = folders.get(self.path)
            if (not self.allowed(dest) or not dest.is_dir()
                    or self.headers.get('Origin') != 'http://'+host
                    or self.headers.get('X-Finder') != '1'):
                return self.send_error(403)
            result = subprocess.run(['/usr/bin/open', '-a', 'Finder', str(dest)])
            self.send_response(204 if result.returncode == 0 else 500)
            self.end_headers()

        def do_GET(self):
            file = files.get(self.path)
            if not self.allowed(file) or not file.is_file():
                return self.send_error(404)
            total = file.stat().st_size
            first, last = 0, total-1
            rng = self.headers.get('Range')
            if rng:
                match = re.fullmatch(r'bytes=(\d+)-(\d*)', rng)
                if not match:
                    return self.send_error(416)
                first = int(match[1])
                last = min(last, int(match[2] or last))
                if first > last:
                    return self.send_error(416)
            self.send_response(206 if rng else 200)
            self.send_header('Content-Type', mimetypes.guess_type(file.name)[0] or 'application/octet-stream')
            self.send_header('Content-Length', str(last-first+1))
            self.send_header('Cache-Control', 'no-store')
            self.send_header('Referrer-Policy', 'no-referrer')
            self.send_header('Content-Security-Policy', "frame-ancestors 'none'")
            self.send_header('Accept-Ranges','bytes')
            if rng:
                self.send_header('Content-Range', f'bytes {first}-{last}/{total}')
            self.end_headers()
            with file.open('rb') as f:
                f.seek(first)
                while first <= last:
                    chunk = f.read(min(65536,last-first+1))
                    if not chunk:
                        break
                    self.wfile.write(chunk)
                    first += len(chunk)

    httpd = ThreadingHTTPServer(('127.0.0.1',0), Handler)
    host = '127.0.0.1:'+str(httpd.server_port)
    return httpd, 'http://'+host+prefix


if __name__ == '__main__':
    httpd, url = server(Path(__file__).parent)
    with httpd:
        print('本机发布页 · 关闭此窗口或按 Control-C 结束服务。', url)
        webbrowser.open(url)
        try:
            httpd.serve_forever()
        except KeyboardInterrupt:
            pass
