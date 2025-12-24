from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import urlparse
import urllib.request
import urllib.error
import os

# ВАЖНО: базовый URL твоего API Gateway
API_BASE = os.environ.get(
    "API_BASE",
    "https://d5ddg91vijf6k8tt24l9.emzafcgx.apigw.yandexcloud.net"
).rstrip("/")

STATIC_DIR = os.path.join(os.path.dirname(__file__), "static")


class Handler(SimpleHTTPRequestHandler):
    def translate_path(self, path: str) -> str:
        # раздаём только из ./static
        path = urlparse(path).path
        if path == "/" or path == "":
            path = "/index.html"
        return os.path.join(STATIC_DIR, path.lstrip("/"))

    def do_OPTIONS(self):
        # на всякий случай
        self.send_response(204)
        self.send_header("Access-Control-Allow-Origin", "*")
        self.send_header("Access-Control-Allow-Methods", "GET,POST,OPTIONS")
        self.send_header("Access-Control-Allow-Headers", "Content-Type")
        self.end_headers()

    def do_GET(self):
        if self.path.startswith("/api/"):
            self._proxy()
            return
        super().do_GET()

    def do_POST(self):
        if self.path.startswith("/api/"):
            self._proxy()
            return
        self.send_error(404, "Only /api/* supports POST")

    def _proxy(self):
        # /api/health -> /health
        upstream_path = self.path[len("/api"):]  # сохраняем /... + query
        url = API_BASE + upstream_path

        body = None
        if self.command in ("POST", "PUT", "PATCH"):
            length = int(self.headers.get("Content-Length", "0"))
            body = self.rfile.read(length) if length > 0 else None

        headers = {}
        ct = self.headers.get("Content-Type")
        if ct:
            headers["Content-Type"] = ct

        req = urllib.request.Request(url, data=body, method=self.command, headers=headers)

        try:
            with urllib.request.urlopen(req, timeout=30) as resp:
                resp_body = resp.read()
                self.send_response(resp.status)
                # пробрасываем content-type
                content_type = resp.headers.get("Content-Type")
                if content_type:
                    self.send_header("Content-Type", content_type)
                self.send_header("Access-Control-Allow-Origin", "*")
                self.end_headers()
                self.wfile.write(resp_body)
        except urllib.error.HTTPError as e:
            resp_body = e.read()
            self.send_response(e.code)
            ct = e.headers.get("Content-Type") or "application/json"
            self.send_header("Content-Type", ct)
            self.send_header("Access-Control-Allow-Origin", "*")
            self.end_headers()
            self.wfile.write(resp_body)
        except Exception as e:
            msg = ("{\"error\":\"proxy_failed\",\"details\":\"" + str(e).replace('"', '\\"') + "\"}").encode("utf-8")
            self.send_response(502)
            self.send_header("Content-Type", "application/json; charset=utf-8")
            self.send_header("Access-Control-Allow-Origin", "*")
            self.end_headers()
            self.wfile.write(msg)


def main():
    port = int(os.environ.get("PORT", "8080"))
    httpd = ThreadingHTTPServer(("127.0.0.1", port), Handler)
    print(f"UI: http://127.0.0.1:{port}")
    print(f"Proxy -> {API_BASE}")
    httpd.serve_forever()


if __name__ == "__main__":
    main()
