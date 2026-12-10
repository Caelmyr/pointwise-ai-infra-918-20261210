from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
import sqlite3
from urllib.parse import parse_qsl, urlsplit


def frontend(desk):
    class WorkshopHandler(BaseHTTPRequestHandler):
        def reply(self, status, content):
            body = json.dumps(content, ensure_ascii=False, sort_keys=True).encode()
            self.send_response(status)
            self.send_header('Content-Type', 'application/json; charset=utf-8')
            self.send_header('Content-Length', str(len(body)))
            self.end_headers()
            self.wfile.write(body)

        def do_POST(self):
            self.route(True)

        def do_GET(self):
            self.route(False)

        def route(self, write):
            here = urlsplit(self.path)
            try:
                if write and here.path.startswith('/write/') and not here.query:
                    size = int(self.headers.get('Content-Length', 0))
                    if not 1 <= size <= 850000:
                        self.reply(413, {'error': 'request body outside workshop limit'})
                        return
                    form = json.loads(self.rfile.read(size))
                    outcome = desk.submit(here.path.removeprefix('/write/'), form)
                elif not write and (here.path == '/healthz' or here.path.startswith('/read/')):
                    params = parse_qsl(here.query, keep_blank_values=True, strict_parsing=True, max_num_fields=12)
                    if len(params) != len(dict(params)):
                        raise ValueError('ambiguous query field')
                    name = 'healthz' if here.path == '/healthz' else here.path.removeprefix('/read/')
                    outcome = desk.show(name, dict(params))
                else:
                    raise LookupError('unknown stockroom path')
            except LookupError as issue:
                self.reply(404, {'error': str(issue)})
            except (ValueError, TypeError) as issue:
                self.reply(400, {'error': str(issue)})
            except (sqlite3.Error, OSError) as issue:
                self.reply(503, {'error': str(issue)})
            else:
                self.reply(200, outcome)
    return WorkshopHandler


def serve(desk, host, port):
    with ThreadingHTTPServer((host, port), frontend(desk)) as listener:
        listener.serve_forever()
