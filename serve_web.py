"""Run the participant website on this laptop (same page and saving code as on Vercel).

    python serve_web.py            then open http://localhost:8000
                                   bakery only:   http://localhost:8000/?task=bakery
                                   demo, no save: http://localhost:8000/?task=bakery&demo=1

Answers go to the Neon database in api_key.env (DATABASE_URL). With no database set it still
runs, but nothing is saved (use it for the screen-share demo).
"""
import importlib.util
import os
import sys
from http.server import ThreadingHTTPServer

HERE = os.path.dirname(os.path.abspath(__file__))
try:
    from dotenv import load_dotenv
    load_dotenv(os.path.join(HERE, "api_key.env"), override=True)
except ImportError:
    pass

spec = importlib.util.spec_from_file_location("study", os.path.join(HERE, "web", "api", "study.py"))
study = importlib.util.module_from_spec(spec)
spec.loader.exec_module(study)
INDEX = os.path.join(HERE, "web", "public", "index.html")
HAS_DB = bool((os.environ.get("DATABASE_URL") or "").strip()) and "paste" not in os.environ.get("DATABASE_URL", "")


class Handler(study.handler):
    def do_GET(self):
        if self.path.startswith("/api/study"):
            return super().do_GET()
        name = self.path.split("?")[0].strip("/").removesuffix(".html") or "index"
        page = os.path.join(HERE, "web", "public", name + ".html")
        if name not in ("index", "home", "ai") or not os.path.exists(page):
            page = INDEX
        data = open(page, "rb").read()
        self.send_response(200)
        self.send_header("Content-Type", "text/html; charset=utf-8")
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def do_POST(self):
        if HAS_DB:
            return super().do_POST()
        self._json(200, {"ok": True, "saved": False})   # no database: demo only

    def log_message(self, *a):
        pass


if __name__ == "__main__":
    port = int(sys.argv[1]) if len(sys.argv) > 1 else 8000
    print(f"Study page: http://localhost:{port}   (bakery only: http://localhost:{port}/?task=bakery)")
    print(f"Study home: http://localhost:{port}/home   (the AI player page needs the website; it runs on Vercel)")
    print("Saving to the database." if HAS_DB else "No DATABASE_URL: NOTHING IS SAVED (demo only).")
    ThreadingHTTPServer(("127.0.0.1", port), Handler).serve_forever()
