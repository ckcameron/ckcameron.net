"""Offline CI server applying the exact deployed document and worker CSPs."""
import argparse
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
import re
ROOT = Path(__file__).resolve().parents[1]
NORMAL, WORKER = re.findall(r'ContentSecurityPolicy: "([^"]+)"',
                            (ROOT / 'infrastructure/site.yaml').read_text())
class Handler(SimpleHTTPRequestHandler):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, directory=str(ROOT / 'site'), **kwargs)
    def end_headers(self):
        policy = WORKER if self.path.split('?')[0] == '/assets/zsh/worker.js' else NORMAL
        self.send_header('Content-Security-Policy', policy)
        self.send_header('X-Content-Type-Options', 'nosniff')
        super().end_headers()
if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('--port', type=int, default=8912)
    parser.add_argument('--legacy-worker-csp', action='store_true',
                        help='Negative WebKit regression fixture: pre-fix worker policy only')
    args = parser.parse_args()
    if args.legacy_worker_csp:
        assert "worker-src 'self' blob:;" in WORKER
        WORKER = WORKER.replace("worker-src 'self' blob:;", "worker-src blob:;")
    ThreadingHTTPServer(('127.0.0.1', args.port), Handler).serve_forever()
