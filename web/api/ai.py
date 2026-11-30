"""Vercel function: the AI player. Plays ONE game per request and saves it to Neon.

The "Run AI" page (web/public/ai.html) calls this in a loop, so a whole batch is many short
requests, each well inside Vercel's time limit.

GET  /api/ai?check=1   -> is the Groq key / database / password set? (shows no secrets)
POST /api/ai           -> JSON {password, task, model, ...}; plays one game, saves, returns a summary
     task = "bakery"   -> 5-day croissant game        {margin, arm, style, run}
            "cart"     -> one Zipcart shopping trip   {context, trial}
            "cue"      -> one weekly newsvendor order {margin, style, run}

Vercel environment variables:
  SCMCFP        your Groq key
  DATABASE_URL  your Neon string (same as the study page)
  AI_PASSWORD   anyone running the AI must type this (protects your Groq quota)
  AI_MODELS     optional, comma-separated list of allowed models
"""
import hmac
import json
import os
import sys
import time
from http.server import BaseHTTPRequestHandler
from urllib.parse import parse_qs, urlparse

os.environ.setdefault("LLM_SDK_RETRIES", "2")   # keep each request short
os.environ.setdefault("LLM_RETRIES", "3")
os.environ.setdefault("LLM_TIMEOUT", "90")

HERE = os.path.dirname(os.path.abspath(__file__))
for p in (os.path.join(HERE, "..", "lib"), os.path.join(HERE, "lib")):
    if os.path.isdir(p):
        sys.path.insert(0, os.path.abspath(p))

from sandbox import bakery as bk          # noqa: E402  (copied into web/lib by build_web.py)
from sandbox import newsvendor as nv      # noqa: E402
from sandbox import qcommerce as qc       # noqa: E402

DEFAULT_MODELS = ["groq:openai/gpt-oss-120b", "groq:openai/gpt-oss-20b", "groq:qwen/qwen3.8-27b",
                  "mock:bakery", "mock:cart", "mock:newsvendor"]
CART_SEED0, CUE_SEED0 = 1000, 9000
SCHEMA = """
create table if not exists ai_results (
    id bigserial primary key, created_at timestamptz not null default now(),
    run_file text not null, task text not null, model text, payload jsonb not null);
create index if not exists ai_results_task on ai_results (task);
create index if not exists ai_results_run_file on ai_results (run_file);
"""


def models():
    env = [m.strip() for m in (os.environ.get("AI_MODELS") or "").split(",") if m.strip()]
    return env or DEFAULT_MODELS


def _password():
    return (os.environ.get("AI_PASSWORD") or os.environ.get("APP_PASSWORD") or "").strip()


def _db_url():
    for name in ("DATABASE_URL", "POSTGRES_URL", "NEON_DATABASE_URL"):
        u = (os.environ.get(name) or "").strip()
        if u:
            if u.startswith("psql"):
                u = u[4:].strip()
            return u.strip("'\"").strip()
    return ""


def _save(run_file, rows):
    import psycopg
    url = _db_url()
    if not url:
        raise RuntimeError("DATABASE_URL is not set in Vercel")
    with psycopg.connect(url, autocommit=True, connect_timeout=20) as c:
        c.execute(SCHEMA)
        for r in rows:
            c.execute("insert into ai_results (run_file, task, model, payload) values (%s, %s, %s, %s)",
                      (run_file, r.get("task"), r.get("model"), json.dumps(r, default=str)))


def _int(body, key, lo, hi):
    v = int(body.get(key, 0))
    if not lo <= v <= hi:
        raise ValueError(f"{key} must be between {lo} and {hi}")
    return v


def play(body):
    task, model = body.get("task"), body.get("model")
    if model not in models():
        raise ValueError("model not allowed")
    temp = float(body.get("temperature", 1.0))
    if not 0 <= temp <= 1.5:
        raise ValueError("temperature must be between 0 and 1.5")
    if task == "bakery":
        margin, arm, style = body.get("margin"), body.get("arm"), body.get("style")
        if margin not in bk.MARGINS or arm not in bk.ARMS or style not in bk.STYLES:
            raise ValueError("bad margin, group or style")
        run = _int(body, "run", 0, 999)
        rows = bk.run_game(model, margin, arm, style, run, temp, bk.PATH_SEED0 + run % bk.N_PATHS)
        summary = dict(orders=[r["order"] for r in rows], demand=[r["demand"] for r in rows],
                       profit=sum(r["profit"] for r in rows), best=round(bk.optimal(margin)[1]))
    elif task == "cart":
        context = body.get("context")
        if context not in qc.CONTEXTS:
            raise ValueError("bad context")
        trial = _int(body, "trial", 0, 999)
        r = qc.run_trial(model, context, trial, CART_SEED0 + trial, temp)
        rows = [r]
        page = {p["id"]: p for p in r["page"]}
        extras = [page[c]["name"] for c in r["cart"] if c in page and page[c]["impulse"]]
        total = sum(page[c]["price"] for c in r["cart"] if c in page)
        summary = dict(ok=r["parsed_ok"], items=len(r["cart"]), extras=extras, total=total)
    elif task == "cue":
        margin, style = body.get("margin"), body.get("style")
        if margin not in nv.MARGINS or style not in nv.STYLES:
            raise ValueError("bad margin or style")
        run = _int(body, "run", 0, 999)
        r = nv.with_cue(model, margin, style, run, temp, CUE_SEED0 + run)
        rows = [r]
        summary = dict(order=r["order"], last_week=r["last_week"], trend=r["trend"], best=round(r["q_star"]))
    else:
        raise ValueError("unknown task")
    run_file = str(body.get("run_file") or f"{'newsvendor' if task == 'cue' else task}_web.jsonl")[:80]
    for r in rows:
        r["temperature"] = temp        # so runs at different settings can be told apart later
    saved = False
    if not model.startswith("mock:"):           # test runs are never saved
        _save(run_file, rows)
        saved = True
    return dict(summary, saved=saved)


class handler(BaseHTTPRequestHandler):
    def _json(self, code, obj):
        data = json.dumps(obj, default=str).encode()
        self.send_response(code)
        self.send_header("Content-Type", "application/json")
        self.send_header("Cache-Control", "no-store")
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def do_GET(self):
        if "check" in parse_qs(urlparse(self.path).query):
            from sandbox.llm import _key
            return self._json(200, {"groq_key_set": bool(_key("groq")), "database_set": bool(_db_url()),
                                    "password_set": bool(_password()), "models": models()})
        self._json(400, {"error": "use POST, or ?check=1"})

    def do_POST(self):
        try:
            n = int(self.headers.get("Content-Length") or 0)
            if n > 5000:
                return self._json(413, {"error": "too large"})
            body = json.loads(self.rfile.read(n) or b"{}")
            pw = _password()
            if not pw:
                return self._json(403, {"error": "Set AI_PASSWORD in Vercel (Settings > Environment Variables), "
                                                 "then redeploy"})
            if not hmac.compare_digest(str(body.get("password", "")).encode(), pw.encode()):
                time.sleep(1)
                return self._json(401, {"error": "wrong password"})
            t0 = time.time()
            out = play(body)
            out["seconds"] = round(time.time() - t0, 1)
            self._json(200, out)
        except ValueError as e:
            self._json(400, {"error": str(e)[:200]})
        except Exception as e:
            msg = str(e)
            if "No API key for groq" in msg:
                return self._json(500, {"error": "No Groq key: add SCMCFP in Vercel (Settings > Environment "
                                                 "Variables), then redeploy"})
            code = 429 if ("429" in msg or "rate limit" in msg.lower()) else 500
            print("AI run failed:", msg[:300])
            self._json(code, {"error": msg[:300]})
