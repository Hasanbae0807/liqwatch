"""LiqWatch HTTP server: dashboard + JSON API. Stdlib only.

Endpoints:
  GET /              dashboard (single-file HTML, auto-refresh)
  GET /api/status    mode / venue / source status
  GET /api/events    ?limit=N — newest-first normalized liquidation events
  GET /api/stats     engine aggregates + per-market table + clusters
  GET /api/clusters  cluster list only
  GET /api/health    liveness probe
"""

import json
import os
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import urlparse, parse_qs

_HERE = os.path.dirname(os.path.abspath(__file__))
with open(os.path.join(_HERE, "dashboard.html"), "rb") as fh:
    DASHBOARD = fh.read()


def make_handler(engine, source, cfg):
    class Handler(BaseHTTPRequestHandler):
        protocol_version = "HTTP/1.1"

        def log_message(self, *args):  # keep stdout clean
            pass

        def _send(self, code, body, ctype="application/json"):
            data = body if isinstance(body, bytes) else body.encode()
            self.send_response(code)
            self.send_header("Content-Type", ctype)
            self.send_header("Content-Length", str(len(data)))
            self.end_headers()
            self.wfile.write(data)

        def _json(self, obj, code=200):
            self._send(code, json.dumps(obj), "application/json")

        def do_GET(self):
            parsed = urlparse(self.path)
            path = parsed.path
            qs = parse_qs(parsed.query)
            if path == "/":
                self._send(200, DASHBOARD, "text/html; charset=utf-8")
            elif path == "/api/health":
                self._json({"ok": True, "events": len(engine)})
            elif path == "/api/status":
                st = dict(source.status)
                st["venue"] = cfg.venue
                st["venue_note"] = cfg.venue_info["note"]
                st["mode"] = cfg.effective_mode()
                self._json(st)
            elif path == "/api/events":
                try:
                    limit = min(int(qs.get("limit", ["100"])[0]), 500)
                except ValueError:
                    limit = 100
                self._json({"events": [e.to_dict() for e in engine.latest(limit)]})
            elif path == "/api/stats":
                self._json(engine.stats())
            elif path == "/api/clusters":
                self._json({"clusters": engine.detect_clusters()})
            else:
                self._json({"error": "not found"}, 404)

    return Handler


def serve(cfg, engine, source):
    handler = make_handler(engine, source, cfg)
    httpd = ThreadingHTTPServer((cfg.host, cfg.port), handler)
    thread = threading.Thread(target=source.run, args=(engine,), daemon=True)
    thread.start()
    print(f"LiqWatch [{cfg.venue}/{cfg.effective_mode()}] on http://{cfg.host}:{cfg.port}")
    try:
        httpd.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        source.stop()
        httpd.shutdown()
