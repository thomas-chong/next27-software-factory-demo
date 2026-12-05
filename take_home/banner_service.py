"""Fixed inert banner reference — not yet run on Google Cloud."""
import os
from http.server import BaseHTTPRequestHandler, HTTPServer

BANNER = b"Software factory demo\n"


class BannerHandler(BaseHTTPRequestHandler):
    def do_GET(self):
        body = BANNER if self.path == "/" else b"Not found\n"
        self.send_response(200 if self.path == "/" else 404)
        self.send_header("Content-Type", "text/plain; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)


def main():
    with HTTPServer(("0.0.0.0", int(os.environ.get("PORT", "8080"))), BannerHandler) as server:
        server.serve_forever()


if __name__ == "__main__":
    main()
