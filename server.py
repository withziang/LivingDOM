"""Loopback-only LivingDOM demo. Run with python server.py."""
import argparse
import json
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

from editions import Editions, WEB

APP = "http://127.0.0.1:8000"
ART = "http://127.0.0.1:8001"
HOST_POLICY = ("default-src 'none'; img-src data:; script-src 'self'; style-src 'self'; "
               f"connect-src 'self'; frame-src 'self' {ART}; frame-ancestors 'none'; base-uri 'none'")
ART_POLICY = ("default-src 'none'; script-src 'unsafe-inline'; style-src 'unsafe-inline'; "
              f"frame-ancestors {APP}; form-action 'none'; base-uri 'none'; sandbox allow-scripts")


class Handler(BaseHTTPRequestHandler):
    def send(self, mime, body, *, artwork=False):
        self.send_response(200)
        self.send_header("Content-Type", mime + "; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("Referrer-Policy", "no-referrer")
        self.send_header("Permissions-Policy", "camera=(), microphone=(), geolocation=()")
        self.send_header("Content-Security-Policy", ART_POLICY if artwork else HOST_POLICY)
        self.end_headers()
        self.wfile.write(body)

    def valid_host(self):
        return self.headers.get("Host") == f"127.0.0.1:{self.server.server_port}"

    def do_GET(self):
        if not self.valid_host():
            return self.send_error(403)
        # Only the exact bundled template is eligible for the loopback fallback.
        # Remove this route before enabling arbitrary model-generated documents.
        prefix = "/art/" if self.server.art else "/trusted-demo/"
        if self.path.startswith(prefix):
            data = self.server.store.artifact(self.path[len(prefix):])
            if data:
                return self.send("text/html", data, artwork=True)
        elif not self.server.art:
            files = {"/": ("text/html", "index.html"), "/app.js": ("text/javascript", "app.js"),
                     "/style.css": ("text/css", "style.css")}
            if self.path in files:
                mime, name = files[self.path]
                return self.send(mime, (WEB / name).read_bytes())
        self.send_error(404)

    def do_POST(self):
        if not self.valid_host() or self.headers.get("Origin") != APP:
            return self.send_error(403)
        if self.server.art or self.path != "/v1/components/tide/resolve":
            return self.send_error(404)
        state = self.server.store.resolve()
        self.log_message("edition %s status=%s available=%s", state["day"],
                         state["status"], bool(state["version"]))
        if state["status"] in ("queued", "running"):
            self.server.wake.set()
        self.send("application/json", json.dumps(state).encode())


def serve(store):
    wake = threading.Event()

    def worker():
        while True:
            wake.wait(2)
            wake.clear()
            store.work()

    with ThreadingHTTPServer(("127.0.0.1", 8000), Handler) as host, \
         ThreadingHTTPServer(("127.0.0.1", 8001), Handler) as art:
        for server in (host, art):
            server.art = server is art
            server.store = store
            server.wake = wake
        for target in (worker, art.serve_forever):
            threading.Thread(target=target, daemon=True).start()
        print(APP, flush=True)
        host.serve_forever()


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--data", default=".data")
    parser.add_argument("--replace", action="store_true", help="Queue replacement and exit")
    args = parser.parse_args()
    store = Editions(args.data)
    if args.replace:
        print(store.resolve(replace=True))
    else:
        serve(store)
