#!/usr/bin/env python3
"""Live preview of sleep-nod.com.

  python3 live.py

Opens the site in the browser. Edit language.md and save: the page reloads.
Edit a works page in the vault and save: the works list is pulled again.

The preview shows the draft view, with blanks in brackets and empty picture
slots. The note in the corner of the page lists what is still open and
switches to the site as it will publish. Nothing here is public.
Stop it with Ctrl-C.
"""
import argparse
import http.server
import json
import os
import subprocess
import sys
import threading
import time
import traceback
import urllib.parse
import webbrowser

import build as site

HERE = site.HERE
LIVE = os.path.join(HERE, '.live')
PULL = os.path.join(HERE, 'pull-works.py')
DEFAULT_VAULT = os.path.normpath(os.path.join(HERE, '..', 'sleep-nod'))
VAULT_PAGES = ['Live Works.md', 'Dance for Film.md', 'Collaborations.md', 'Music and Sound.md', 'Writing.md', 'About.md']

state = {'version': 0, 'error': '', 'pull_error': '', 'pull_notes': [], 'built': False, 'opens': [], 'warnings': [], 'works': 0}

# Shown when there is no page to serve yet, so the note in the corner can still say why and reload after the fix.
WAITING = ('<!doctype html>\n<html lang="en">\n<head>\n<meta charset="utf-8">\n<title>Sleep Nod preview</title>\n</head>\n'
           '<body style="margin:0;padding:24px;background:#000;color:#bcbcbc;font:14px/1.5 ui-monospace,Menlo,monospace">\n'
           '<p>No page to show yet. This reloads by itself when the build works.</p>\n'
           '<script src="/__live.js" data-view="%s"></script>\n</body>\n</html>\n')

CLIENT = r"""
(function () {
  var me = document.currentScript;
  var view = me.getAttribute('data-view');
  var version = null;
  var bar = document.createElement('div');
  bar.setAttribute('style', 'position:fixed;left:12px;bottom:12px;z-index:9999;box-sizing:border-box;' +
    'max-width:min(560px,calc(100vw - 24px));max-height:70vh;overflow:auto;padding:8px 12px;' +
    'font:12px/1.5 ui-monospace,Menlo,monospace;background:#141312;color:#bcbcbc;border:1px solid #77736b;');
  function el(tag, text, style) {
    var e = document.createElement(tag);
    if (text) e.textContent = text;
    if (style) e.setAttribute('style', style);
    return e;
  }
  function list(title, items, colour, key) {
    var d = el('details', '', 'margin-top:4px');
    var s = el('summary', title, 'cursor:pointer;color:' + colour);
    d.appendChild(s);
    var ul = el('ul', '', 'margin:6px 0 2px;padding-left:18px');
    items.forEach(function (i) { ul.appendChild(el('li', i, 'margin:0 0 4px')); });
    d.appendChild(ul);
    try { d.open = sessionStorage.getItem(key) === '1'; } catch (e) {}
    d.addEventListener('toggle', function () { try { sessionStorage.setItem(key, d.open ? '1' : '0'); } catch (e) {} });
    return d;
  }
  function draw(s) {
    bar.textContent = '';
    var top = el('div', view === 'draft' ? 'Draft view. ' : 'As it will publish. ');
    var other = el('a', view === 'draft' ? 'See it as it will publish' : 'Back to the draft view', 'color:#e1b53f');
    var path = location.pathname;
    other.href = (view === 'draft' ? '/published' + path : path.replace(/^\/published/, '') || '/') + location.search + location.hash;
    top.appendChild(other);
    bar.appendChild(top);
    if (s.error) {
      bar.appendChild(el('div', s.built ? 'Could not build. The page shows the last good version.' : 'Could not build.', 'margin-top:6px;color:#e1b53f'));
      bar.appendChild(el('pre', s.error, 'white-space:pre-wrap;margin:6px 0 0;font:inherit'));
    }
    if (s.pull_error) {
      bar.appendChild(el('div', 'Could not read the works from the vault. The page uses the works list as it was.', 'margin-top:6px;color:#e1b53f'));
      bar.appendChild(el('pre', s.pull_error, 'white-space:pre-wrap;margin:6px 0 0;font:inherit'));
    }
    if (s.error) return;
    if (s.pull_notes.length) bar.appendChild(list(s.pull_notes.length + ' notes from the vault', s.pull_notes, '#bcbcbc', 'sn-live-vault'));
    if (s.warnings.length) bar.appendChild(list(s.warnings.length + ' looks wrong', s.warnings, '#e1b53f', 'sn-live-wrong'));
    if (s.opens.length) bar.appendChild(list(s.opens.length + ' still open, left off the published site', s.opens, '#bcbcbc', 'sn-live-open'));
  }
  function tick() {
    fetch('/__live', { cache: 'no-store' }).then(function (r) { return r.json(); }).then(function (s) {
      if (version === null) { version = s.version; draw(s); return; }
      if (s.version === version) return;
      if (s.error) { version = s.version; draw(s); return; }
      location.reload();
    }).catch(function () {});
  }
  document.body.appendChild(bar);
  tick();
  setInterval(tick, 700);
})();
"""


def snapshot(vault):
    """Modified times of everything a rebuild depends on."""
    paths = [site.LANGUAGE, site.WORKS]
    for folder in (site.STATIC, site.IMAGES):
        for base, _, files in os.walk(folder):
            paths += [os.path.join(base, f) for f in files]
    if vault:
        paths += [os.path.join(vault, p) for p in VAULT_PAGES]
    out = {}
    for p in paths:
        try:
            st = os.stat(p)
            out[p] = (st.st_mtime_ns, st.st_size)
        except OSError:
            out[p] = None
    return out


def changed_line(out):
    """True when the pull says it wrote works.json, which is worth a line in the terminal."""
    return 'written to' in (out.splitlines() or [''])[0]


def rebuild(vault, pull):
    error = ''
    report = None
    if pull and vault:
        # A pull that fails leaves works.json as it was. The pages still build; the note in the corner says the pull failed.
        try:
            r = subprocess.run([sys.executable, PULL, '--vault', vault], capture_output=True, text=True)
            state['pull_error'] = (r.stderr or r.stdout).strip() if r.returncode else ''
            if not r.returncode:
                # The puller's notes for the editor: a year that differs, a line it could not read as a work.
                fresh = [l[4:] for l in r.stdout.splitlines() if l.startswith('  - ')]
                if changed_line(r.stdout) or fresh != state['pull_notes']:
                    print(r.stdout.strip())
                state['pull_notes'] = fresh
        except Exception:
            state['pull_error'] = traceback.format_exc()
    try:
        site.build(out=os.path.join(LIVE, 'draft'), draft=True)
        report = site.build(out=os.path.join(LIVE, 'published'), draft=False)
    except site.BuildError as e:
        error = str(e)
    except Exception:
        error = traceback.format_exc()
    if report:
        state.update(opens=report['opens'], warnings=report['warnings'], works=report['works'], built=True)
    state['error'] = error
    state['built'] = state['built'] or os.path.isfile(os.path.join(LIVE, 'draft', 'index.html'))   # pages from an earlier run count
    state['version'] += 1
    return error


def said(error):
    """What the terminal says after a rebuild."""
    line = ('Could not build:\n%s' % error if error else
            '%d works. %d blanks open. %d look wrong.' % (state['works'], len(state['opens']), len(state['warnings'])))
    if state['pull_error']:
        line += '\nCould not read the works from the vault, so the works list is as it was:\n%s' % state['pull_error']
    return line


class Handler(http.server.BaseHTTPRequestHandler):
    def log_message(self, *args):
        pass

    def send(self, body, kind, status=200):
        self.send_response(status)
        self.send_header('Content-Type', kind)
        self.send_header('Content-Length', str(len(body)))
        self.send_header('Cache-Control', 'no-store')
        self.end_headers()
        if self.command != 'HEAD':
            self.wfile.write(body)

    def do_HEAD(self):
        self.do_GET()

    def do_GET(self):
        parts = urllib.parse.urlsplit(self.path)
        path = urllib.parse.unquote(parts.path)
        if path == '/__live':
            return self.send(json.dumps(state).encode('utf-8'), 'application/json')
        if path == '/__live.js':
            return self.send(CLIENT.encode('utf-8'), 'text/javascript; charset=utf-8')
        view, rel = 'draft', path
        if path == '/published' or path.startswith('/published/'):
            view, rel = 'published', path[len('/published'):] or '/'
        root = os.path.join(LIVE, view)
        target = os.path.normpath(os.path.join(root, rel.lstrip('/')))
        if target != root and not target.startswith(root + os.sep):
            return self.send(b'Not found', 'text/plain', 404)
        status = 200
        if os.path.isdir(target):
            if not parts.path.endswith('/'):
                self.send_response(301)
                self.send_header('Location', parts.path + '/' + ('?' + parts.query if parts.query else ''))
                self.end_headers()
                return
            target = os.path.join(target, 'index.html')
        elif not os.path.isfile(target) and os.path.isfile(target + '.html'):
            target += '.html'   # old addresses such as /Live+Works
        if not os.path.isfile(target):
            target, status = os.path.join(root, '404.html'), 404
            if not os.path.isfile(target):
                # Nothing has built yet. Serve a page that can show the error and reload once it is fixed.
                return self.send((WAITING % view).encode('utf-8'), 'text/html; charset=utf-8', 404)
        with open(target, 'rb') as f:
            body = f.read()
        if target.endswith('.html'):
            text = body.decode('utf-8')
            if view == 'published':
                text = text.replace('<base href="/">', '<base href="/published/">')
            tag = '<script src="/__live.js" data-view="%s"></script>\n</body>' % view
            body = text.replace('</body>', tag, 1).encode('utf-8')
            return self.send(body, 'text/html; charset=utf-8', status)
        kind = {'.css': 'text/css; charset=utf-8', '.js': 'text/javascript; charset=utf-8', '.svg': 'image/svg+xml',
                '.woff2': 'font/woff2', '.json': 'application/json', '.xml': 'application/xml', '.txt': 'text/plain; charset=utf-8',
                '.jpg': 'image/jpeg', '.jpeg': 'image/jpeg', '.png': 'image/png', '.webp': 'image/webp', '.gif': 'image/gif',
                '.avif': 'image/avif'}.get(os.path.splitext(target)[1].lower(), 'application/octet-stream')
        return self.send(body, kind, status)


def serve(port):
    for p in range(port, port + 20):
        try:
            return http.server.ThreadingHTTPServer(('127.0.0.1', p), Handler)
        except OSError:
            continue
    raise SystemExit('live: no free port between %d and %d.' % (port, port + 19))


def main(argv=None):
    ap = argparse.ArgumentParser(description='Live preview of sleep-nod.com.')
    ap.add_argument('--port', type=int, default=4747)
    ap.add_argument('--vault', default=os.environ.get('SLEEPNOD_VAULT') or DEFAULT_VAULT,
                    help='folder with the vault pages (default: ../sleep-nod)')
    ap.add_argument('--no-open', action='store_true', help='do not open the browser')
    args = ap.parse_args(argv)
    vault = os.path.abspath(os.path.expanduser(args.vault))
    if not os.path.isdir(vault):
        print('No vault at %s. Works come from works.json as it stands.' % vault)
        vault = ''

    error = rebuild(vault, pull=True)
    server = serve(args.port)
    url = 'http://localhost:%d/' % server.server_address[1]
    threading.Thread(target=server.serve_forever, daemon=True).start()
    print('Live preview: %s' % url)
    print('Edit language.md%s and save. Ctrl-C stops.' % (' or a vault page' if vault else ''))
    print(said(error))
    if not args.no_open:
        webbrowser.open(url)

    before = snapshot(vault)
    try:
        while True:
            time.sleep(0.4)
            now = snapshot(vault)
            if now == before:
                continue
            time.sleep(0.15)   # let the editor finish writing
            now = snapshot(vault)
            changed = [p for p in now if now[p] != before.get(p)]
            from_vault = any(vault and p.startswith(vault + os.sep) for p in changed)
            error = rebuild(vault, pull=from_vault)
            # Keep the picture from before the rebuild, so a save that landed during it is caught on the next pass.
            # Only works.json is read again: the pull may have just rewritten it.
            before = now
            try:
                st = os.stat(site.WORKS)
                before[site.WORKS] = (st.st_mtime_ns, st.st_size)
            except OSError:
                before[site.WORKS] = None
            names = ', '.join(sorted(os.path.basename(p) for p in changed))
            stamp = time.strftime('%H:%M:%S')
            print('%s  %s saved. %s' % (stamp, names, said(error)))
    except KeyboardInterrupt:
        print('\nStopped.')
        return 0


if __name__ == '__main__':
    sys.exit(main())
