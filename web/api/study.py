"""Vercel function for the participant website.

GET  /api/study?margin=high|low   -> {"advice": <AI's average order, or null>}
POST /api/study  JSON body        -> saves one answer to the Neon database
                                     kind = cart | newsvendor | bakery (one row per bakery day)

Needs one environment variable in Vercel: DATABASE_URL (the Neon connection string).
Uses the same tables as the laptop app (sandbox/storage.py), so both see the same data.
"""
import json
import os
import re
from http.server import BaseHTTPRequestHandler
from urllib.parse import parse_qs, urlparse

SCHEMA = """
create table if not exists ai_results (
    id bigserial primary key, created_at timestamptz not null default now(),
    run_file text not null, task text not null, model text, payload jsonb not null);
create table if not exists human_cart (
    id bigserial primary key, created_at timestamptz not null default now(), code text not null);
create table if not exists human_newsvendor (
    id bigserial primary key, created_at timestamptz not null default now(),
    margin text, last_week integer, trend boolean, order_qty integer,
    initial_order integer, ai_advice integer, final_order integer);
create table if not exists human_bakery (
    id bigserial primary key, created_at timestamptz not null default now(),
    pid text not null, margin text, arm text, path_seed integer, day integer,
    order_qty integer, demand integer, trend_shown boolean, seconds integer);
"""
SEEDS = range(1000, 1040)          # the 40 shop screens the website can show
PID_RE = re.compile(r"^[a-z0-9-]{4,40}$")
ID_RE = re.compile(r"^[A-Za-z0-9]{1,6}$")
ORDER_RE = re.compile(r"ORDER\s*[:=]\s*\**\s*([0-9][0-9,]*\.?[0-9]*)", re.I)


def _url():
    """The Neon connection string. Accepts the names Vercel's Neon integration uses, and cleans
    common copy-paste slips: surrounding quotes, or the "psql '...'" wrapper Neon shows."""
    for name in ("DATABASE_URL", "POSTGRES_URL", "NEON_DATABASE_URL", "DATABASE_URL_UNPOOLED"):
        u = (os.environ.get(name) or "").strip()
        if u:
            if u.startswith("psql"):
                u = u[4:].strip()
            return u.strip("'\"").strip(), name
    return "", None


class DBError(Exception):
    pass


def _db():
    try:
        import psycopg
    except Exception as e:
        raise DBError(f"psycopg not installed: check web/requirements.txt ({str(e)[:80]})")
    url, name = _url()
    if not url:
        raise DBError("DATABASE_URL is not set in Vercel (Settings > Environment Variables, tick Production, "
                      "then Redeploy)")
    if not url.startswith(("postgres://", "postgresql://")):
        raise DBError(f"{name} doesn't look like a Postgres URL (it should start with postgresql://)")
    try:
        conn = psycopg.connect(url, autocommit=True, connect_timeout=20)
    except Exception as e:
        raise DBError("could not connect to the database: " + str(e).split("\n")[0].replace(url, "[url]")[:160])
    conn.execute(SCHEMA)
    return conn


def _qty(v):
    if v is None:
        return None
    v = int(v)
    if not 0 <= v <= 300:
        raise ValueError("order must be between 0 and 300")
    return v


def _advice(margin):
    """Average order of the AI 'reason it out' answers for this margin (cue runs first, else one-shot)."""
    with _db() as c:
        rows = c.execute(
            "select payload->>'mode', payload->>'reply' from ai_results "
            "where task = 'newsvendor' and payload->>'margin' = %s and payload->>'style' = 'reason' "
            "and payload->>'mode' in ('cue', 'one_shot')", (margin,)).fetchall()
    def orders(mode):
        out = []
        for m, reply in rows:
            if m != mode:
                continue
            hits = ORDER_RE.findall(re.sub(r"<think>.*?</think>", "", reply or "", flags=re.S))
            if hits:
                out.append(float(hits[-1].replace(",", "")))
        return out
    q = orders("cue") or orders("one_shot")
    return round(sum(q) / len(q)) if q else None


def _save(body):
    kind = body.get("kind")
    if kind == "cart":
        seed = int(body["seed"])
        if seed not in SEEDS:
            raise ValueError("unknown screen")
        items = [str(i) for i in body.get("items", [])][:25]
        if not all(ID_RE.match(i) for i in items):
            raise ValueError("bad item id")
        secs = max(0, min(int(body.get("seconds", 0)), 36000))
        code = f"HUMAN|{seed}|{'+'.join(items)}|{secs}s"
        with _db() as c:
            c.execute("insert into human_cart (code) values (%s)", (code,))
        return
    if kind == "newsvendor":
        margin = body.get("margin")
        if margin not in ("high", "low"):
            raise ValueError("bad margin")
        lw = int(body["last_week"])
        if not 1 <= lw <= 300:
            raise ValueError("bad last_week")
        initial = _qty(body.get("initial_order"))
        if initial is None:
            raise ValueError("missing order")
        with _db() as c:
            c.execute("insert into human_newsvendor (margin, last_week, trend, order_qty, initial_order, ai_advice, "
                      "final_order) values (%s, %s, %s, %s, %s, %s, %s)",
                      (margin, lw, bool(body.get("trend")), initial, initial,
                       _qty(body.get("ai_advice")), _qty(body.get("final_order"))))
        return
    if kind == "bakery":
        pid = str(body.get("pid", ""))
        if not PID_RE.match(pid):
            raise ValueError("bad pid")
        margin, arm = body.get("margin"), body.get("arm")
        if margin not in ("high", "low") or arm not in ("trend", "control"):
            raise ValueError("bad margin or arm")
        day, path_seed, demand = int(body["day"]), int(body["path_seed"]), int(body["demand"])
        if not (1 <= day <= 5 and 5000 <= path_seed < 5020 and 1 <= demand <= 300):
            raise ValueError("bad day, path or demand")
        order = int(body["order"])
        if not 0 <= order <= 1000:
            raise ValueError("order must be between 0 and 1000")
        secs = max(0, min(int(body.get("seconds", 0)), 36000))
        with _db() as c:
            c.execute("insert into human_bakery (pid, margin, arm, path_seed, day, order_qty, demand, trend_shown, "
                      "seconds) values (%s, %s, %s, %s, %s, %s, %s, %s, %s)",
                      (pid, margin, arm, path_seed, day, order, demand, bool(body.get("trend_shown")), secs))
        return
    raise ValueError("unknown kind")


class handler(BaseHTTPRequestHandler):
    def _json(self, code, obj):
        data = json.dumps(obj).encode()
        self.send_response(code)
        self.send_header("Content-Type", "application/json")
        self.send_header("Cache-Control", "no-store")
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def do_GET(self):
        q = parse_qs(urlparse(self.path).query)
        if "check" in q:   # /api/study?check=1  -> is the database reachable? (never shows the URL)
            try:
                with _db() as c:
                    n = c.execute("select count(*) from human_bakery").fetchone()[0]
                return self._json(200, {"ok": True, "env_var": _url()[1], "bakery_rows": n})
            except Exception as e:
                return self._json(200, {"ok": False, "problem": str(e)[:300]})
        margin = q.get("margin", [""])[0]
        if margin not in ("high", "low"):
            return self._json(400, {"error": "margin must be high or low"})
        try:
            self._json(200, {"advice": _advice(margin)})
        except Exception:
            self._json(200, {"advice": None})   # no advice is fine; the person just answers once

    def do_POST(self):
        try:
            n = int(self.headers.get("Content-Length") or 0)
            if n > 20000:
                return self._json(413, {"error": "too large"})
            _save(json.loads(self.rfile.read(n) or b"{}"))
            self._json(200, {"ok": True})
        except (ValueError, KeyError, TypeError, json.JSONDecodeError) as e:
            self._json(400, {"error": str(e)[:100]})
        except DBError as e:
            print("DB problem:", e)                     # shows in Vercel > Logs
            self._json(500, {"error": str(e)[:300]})
        except Exception as e:
            print("Save failed:", repr(e)[:300])
            self._json(500, {"error": "could not save: " + str(e)[:200]})
