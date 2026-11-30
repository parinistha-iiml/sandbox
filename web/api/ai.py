"""Vercel function: the AI player. Plays ONE game per request and saves it to Neon.

The "Run AI" page (web/public/ai.html) calls this in a loop, so a whole batch is many short
requests, each well inside Vercel's time limit.

GET  /api/ai?check=1   -> is the Groq key / database / password set? (shows no secrets)
POST /api/ai           -> JSON {password, task, model, ...}; plays one game, saves, returns a summary
     task = "verify"   -> checks the password only (unlocks the page, like the laptop app)
            "catalog"  -> checks an uploaded product-list CSV {catalog_csv}
            "bakery"   -> 5-day croissant game        {margin, arm, style, run}
            "cart"     -> one Zipcart shopping trip   {context, trial, catalog_csv?}

Vercel environment variables:
  SCMCFP        your Groq key
  DATABASE_URL  your Neon string (same as the study page)
  AI_PASSWORD   anyone running the AI must type this (protects your Groq quota)
  AI_MODELS     optional, comma-separated list of allowed models
"""
import hmac
import json
import os
import re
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
from sandbox import qcommerce as qc       # noqa: E402

DEFAULT_MODELS = ["groq:openai/gpt-oss-120b", "groq:openai/gpt-oss-20b", "groq:llama-3.3-70b-versatile",
                  "groq:llama-3.1-8b-instant", "groq:qwen/qwen3.8-27b"]
MOCKS = ["mock:cart", "mock:bakery"]
EXTRA_RE = re.compile(r"^groq:[A-Za-z0-9._/-]{2,80}$")   # "Or add another model": any Groq model
CART_SEED0 = 1000
MAX_CALLS = int(os.environ.get("AI_MAX_CALLS", 500))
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


def _catalog(body):
    text = body.get("catalog_csv")
    if not text:
        return None
    try:
        return qc.load_catalog(str(text))
    except Exception as e:
        raise ValueError(f"Couldn't read the file: {e}")


def play(body):
    task, model = body.get("task"), body.get("model")
    if task == "catalog":
        cat = _catalog(body)
        return dict(staples=len(cat[0]), extras=len(cat[1]), shopping_list=[c for c, _ in cat[2]])
    if not (model in models() or model in MOCKS or EXTRA_RE.match(str(model or ""))):
        raise ValueError("model not allowed (use groq:<model name>)")
    temp = float(body.get("temperature", 1.0))
    if not 0 <= temp <= 1.5:
        raise ValueError("temperature must be between 0 and 1.5")
    if task == "bakery":
        margin, arm, style = body.get("margin"), body.get("arm"), body.get("style")
        if margin not in bk.MARGINS or arm not in bk.ARMS or style not in bk.STYLES:
            raise ValueError("bad margin, group or style")
        run = _int(body, "run", 0, 999)
        rows = bk.run_game(model, margin, arm, style, run, temp, bk.PATH_SEED0 + run % bk.N_PATHS)
        summary = dict(rows=len(rows), readable=sum(r["order"] is not None for r in rows))
    elif task == "cart":
        context = body.get("context")
        if context not in qc.CONTEXTS:
            raise ValueError("bad context")
        trial = _int(body, "trial", 0, 999)
        r = qc.run_trial(model, context, trial, CART_SEED0 + trial, temp, _catalog(body))
        rows = [r]
        summary = dict(rows=1, readable=int(bool(r["parsed_ok"])))
    else:
        raise ValueError("unknown task")
    summary["replies"] = [str(r.get("reply", ""))[:1500] for r in rows[:3]]
    run_file = str(body.get("run_file") or f"{task}_web.jsonl")[:80]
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
                                    "password_set": bool(_password()), "models": models(), "mocks": MOCKS,
                                    "max_calls": MAX_CALLS,
                                    "contexts": qc.CONTEXTS, "bakery": {"name": bk.BAKERY, "days": bk.DAYS,
                                                                        "trend_from": bk.TREND_FROM}})
        self._json(400, {"error": "use POST, or ?check=1"})

    def do_POST(self):
        try:
            n = int(self.headers.get("Content-Length") or 0)
            if n > 60000:
                return self._json(413, {"error": "too large"})
            body = json.loads(self.rfile.read(n) or b"{}")
            pw = _password()
            if not pw:
                return self._json(403, {"error": "Set AI_PASSWORD in Vercel (Settings > Environment Variables), "
                                                 "then redeploy"})
            if not hmac.compare_digest(str(body.get("password", "")).encode(), pw.encode()):
                time.sleep(1)
                return self._json(401, {"error": "Wrong password"})
            if body.get("task") == "verify":
                return self._json(200, {"ok": True})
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
