"""Where results are kept.

If DATABASE_URL is set (in api_key.env, or in the host's Secrets), everything is saved to that
Postgres database, e.g. a free Neon database. Otherwise results stay in files on this laptop,
as before.

Tables (created automatically on first use):
  ai_results        one row per AI decision / shopping trip; the full record is kept as JSON
  human_cart        one row per human shopper (their result code)
  human_newsvendor  one row per human stock decision
  human_bakery      one row per human per bakery day (5 rows per person)
"""
import glob
import json
import os

import pandas as pd

SCHEMA = """
create table if not exists ai_results (
    id          bigserial primary key,
    created_at  timestamptz not null default now(),
    run_file    text not null,
    task        text not null,
    model       text,
    payload     jsonb not null
);
create index if not exists ai_results_task on ai_results (task);
create index if not exists ai_results_run_file on ai_results (run_file);
create table if not exists human_cart (
    id          bigserial primary key,
    created_at  timestamptz not null default now(),
    code        text not null
);
create table if not exists human_newsvendor (
    id            bigserial primary key,
    created_at    timestamptz not null default now(),
    margin        text,
    last_week     integer,
    trend         boolean,
    order_qty     integer,
    initial_order integer,
    ai_advice     integer,
    final_order   integer
);
create table if not exists human_bakery (
    id          bigserial primary key,
    created_at  timestamptz not null default now(),
    pid         text not null,
    margin      text,
    arm         text,
    path_seed   integer,
    day         integer,
    order_qty   integer,
    demand      integer,
    trend_shown boolean,
    seconds     integer
);
"""

BK_COLS = ["pid", "margin", "arm", "path_seed", "day", "order", "demand", "trend_shown", "seconds"]
NV_COLS = ["margin", "order", "initial_order", "ai_advice", "final_order", "last_week", "trend"]
_schema_ready = False


def db_url():
    u = (os.environ.get("DATABASE_URL") or "").strip().strip('"').strip("'")
    return None if not u or "paste" in u else u


def enabled():
    return db_url() is not None


def connect():
    """A new connection. Neon needs SSL; its connection string already says sslmode=require."""
    import psycopg
    global _schema_ready
    conn = psycopg.connect(db_url(), autocommit=True, connect_timeout=20)
    if not _schema_ready:
        conn.execute(SCHEMA)
        _schema_ready = True
    return conn


def status():
    """(ok, message) for the sidebar. Never shows the connection string."""
    if not enabled():
        return False, "No database set: saving to files on this laptop."
    try:
        with connect() as c:
            n = c.execute("select (select count(*) from ai_results), (select count(*) from human_cart), "
                          "(select count(*) from human_newsvendor), (select count(distinct pid) from human_bakery)").fetchone()
        return True, (f"Database connected: {n[0]} AI records, {n[1]} shoppers, {n[2]} stock decisions, "
                      f"{n[3]} bakers.")
    except Exception as e:
        msg = str(e).split("\n")[0]
        url = db_url() or ""
        if url:
            msg = msg.replace(url, "[DATABASE_URL]")
        return False, f"Database error: {msg[:200]}"


# ---------------------------------------------------------------- AI results
def save_ai_rows(run_file, rows, conn=None):
    """Store AI records. run_file is the results file name, so a run can be told apart and re-synced."""
    if not enabled() or not rows:
        return
    own = conn is None
    conn = conn or connect()
    try:
        with conn.cursor() as cur:
            cur.executemany(
                "insert into ai_results (run_file, task, model, payload) values (%s, %s, %s, %s::jsonb)",
                [(run_file, r.get("task", ""), r.get("model"), json.dumps(r, ensure_ascii=False)) for r in rows])
    finally:
        if own:
            conn.close()


def _load_files(pattern):
    rows = []
    for f in sorted(glob.glob(pattern)):
        with open(f, encoding="utf-8") as fh:
            for line in fh:
                if line.strip():
                    try:
                        rows.append(json.loads(line))
                    except json.JSONDecodeError:
                        pass  # a line still being written by a run in progress
    return rows


def load_ai(task):
    """All AI records for 'cart', 'newsvendor' or 'bakery', from the database if set, else from results/ files."""
    if not enabled():
        return _load_files(f"results/{task}_*.jsonl")
    with connect() as c:
        return [r[0] for r in c.execute("select payload from ai_results where task = %s order by id", (task,))]


# ---------------------------------------------------------------- humans
def save_human_cart(code):
    if enabled():
        with connect() as c:
            c.execute("insert into human_cart (code) values (%s)", (code,))
        return
    p = "human/cart_humans.csv"
    df = pd.read_csv(p) if os.path.exists(p) else pd.DataFrame(columns=["code"])
    pd.concat([df, pd.DataFrame({"code": [code]})]).to_csv(p, index=False)


def load_human_cart():
    if enabled():
        with connect() as c:
            return pd.DataFrame(c.execute("select code from human_cart order by id").fetchall(), columns=["code"])
    p = "human/cart_humans.csv"
    return pd.read_csv(p) if os.path.exists(p) else pd.DataFrame(columns=["code"])


def _int(v):
    try:
        return None if v is None or pd.isna(v) else int(v)
    except (TypeError, ValueError):
        return None


def save_human_nv(row):
    if enabled():
        trend = row.get("trend")
        trend = None if trend is None or (isinstance(trend, float) and pd.isna(trend)) else \
            str(trend).lower() in ("true", "1", "1.0")
        with connect() as c:
            c.execute("insert into human_newsvendor (margin, last_week, trend, order_qty, initial_order, ai_advice, "
                      "final_order) values (%s, %s, %s, %s, %s, %s, %s)",
                      (row.get("margin"), _int(row.get("last_week")), trend, _int(row.get("order")),
                       _int(row.get("initial_order")), _int(row.get("ai_advice")), _int(row.get("final_order"))))
        return
    p = "human/newsvendor_humans.csv"
    df = pd.DataFrame([row])
    (pd.concat([pd.read_csv(p), df]) if os.path.exists(p) else df).to_csv(p, index=False)


def load_human_nv():
    if enabled():
        with connect() as c:
            rows = c.execute("select margin, order_qty, initial_order, ai_advice, final_order, last_week, trend "
                             "from human_newsvendor order by id").fetchall()
        return pd.DataFrame(rows, columns=NV_COLS)
    p = "human/newsvendor_humans.csv"
    return pd.read_csv(p) if os.path.exists(p) else pd.DataFrame(columns=NV_COLS)


def save_human_bakery(row):
    if enabled():
        with connect() as c:
            c.execute("insert into human_bakery (pid, margin, arm, path_seed, day, order_qty, demand, trend_shown, "
                      "seconds) values (%s, %s, %s, %s, %s, %s, %s, %s, %s)",
                      (row["pid"], row["margin"], row["arm"], _int(row["path_seed"]), _int(row["day"]),
                       _int(row["order"]), _int(row["demand"]), bool(row["trend_shown"]), _int(row.get("seconds"))))
        return
    p = "human/bakery_humans.csv"
    df = pd.DataFrame([row])[BK_COLS]
    (pd.concat([pd.read_csv(p), df]) if os.path.exists(p) else df).to_csv(p, index=False)


def load_human_bakery():
    if enabled():
        with connect() as c:
            rows = c.execute("select pid, margin, arm, path_seed, day, order_qty, demand, trend_shown, seconds "
                             "from human_bakery order by id").fetchall()
        return pd.DataFrame(rows, columns=BK_COLS)
    p = "human/bakery_humans.csv"
    return pd.read_csv(p) if os.path.exists(p) else pd.DataFrame(columns=BK_COLS)


# ---------------------------------------------------------------- keeping files and database in step
def version():
    """Changes whenever new data arrives, so the Results tab knows when to re-run the analysis."""
    if enabled():
        with connect() as c:
            return tuple(c.execute(
                "select (select coalesce(max(id),0) from ai_results), (select count(*) from ai_results), "
                "(select coalesce(max(id),0) from human_cart), (select count(*) from human_cart), "
                "(select coalesce(max(id),0) from human_newsvendor), (select count(*) from human_newsvendor), "
                "(select coalesce(max(id),0) from human_bakery), (select count(*) from human_bakery)"
            ).fetchone())
    return tuple(sorted((f, os.path.getmtime(f)) for f in glob.glob("results/*.jsonl") + glob.glob("human/*.csv")))


def sync_to_files():
    """Write the database's contents into results/ and human/ so the analysis code can read them.

    AI runs land in their original file names (no double counting). Human CSVs are replaced by the
    database copy; if a local CSV has rows the database doesn't, it is backed up first.
    """
    if not enabled():
        return
    os.makedirs("results", exist_ok=True)
    os.makedirs("human", exist_ok=True)
    with connect() as c:
        runs = {}
        for run_file, payload in c.execute("select run_file, payload from ai_results order by id"):
            runs.setdefault(run_file, []).append(payload)
    for run_file, rows in runs.items():
        name = os.path.basename(run_file)
        if not name.endswith(".jsonl"):
            name += ".jsonl"
        with open(f"results/{name}", "w", encoding="utf-8") as fh:
            for r in rows:
                fh.write(json.dumps(r, ensure_ascii=False) + "\n")
    for path, df in (("human/cart_humans.csv", load_human_cart()), ("human/newsvendor_humans.csv", load_human_nv()),
                     ("human/bakery_humans.csv", load_human_bakery())):
        if os.path.exists(path):
            local = pd.read_csv(path)
            if len(local) > len(df):
                backup = path.replace(".csv", "_local_backup.csv")
                if not os.path.exists(backup):
                    local.to_csv(backup, index=False)
        df.to_csv(path, index=False)


def import_local_files():
    """One-off move of this laptop's existing files into the database. Safe to press twice:
    runs already in the database are skipped, and human answers are copied only into empty tables."""
    if not enabled():
        return "No database set."
    msgs = []
    with connect() as c:
        have = {r[0] for r in c.execute("select distinct run_file from ai_results")}
        n_h_cart = c.execute("select count(*) from human_cart").fetchone()[0]
        n_h_nv = c.execute("select count(*) from human_newsvendor").fetchone()[0]
        added = 0
        for f in sorted(glob.glob("results/*.jsonl")):
            name = os.path.basename(f)
            if name in have or not name.split("_")[0] in ("cart", "newsvendor", "bakery"):
                continue
            rows = _load_files(f)
            save_ai_rows(name, rows, conn=c)
            added += len(rows)
        msgs.append(f"{added} AI records copied")
    hc = "human/cart_humans.csv"
    if os.path.exists(hc):
        if n_h_cart == 0:
            codes = pd.read_csv(hc)["code"].dropna().tolist()
            for code in codes:
                save_human_cart(str(code))
            msgs.append(f"{len(codes)} shoppers copied")
        else:
            msgs.append("shoppers skipped (database already has some)")
    hn = "human/newsvendor_humans.csv"
    if os.path.exists(hn):
        if n_h_nv == 0:
            df = pd.read_csv(hn)
            for _, r in df.iterrows():
                save_human_nv(r.to_dict())
            msgs.append(f"{len(df)} stock decisions copied")
        else:
            msgs.append("stock decisions skipped (database already has some)")
    hb = "human/bakery_humans.csv"
    if os.path.exists(hb):
        with connect() as c:
            n_h_bk = c.execute("select count(*) from human_bakery").fetchone()[0]
        if n_h_bk == 0:
            df = pd.read_csv(hb)
            for _, r in df.iterrows():
                save_human_bakery(r.to_dict())
            msgs.append(f"{len(df)} bakery days copied")
    return "; ".join(msgs) + "."


def delete_all():
    if enabled():
        with connect() as c:
            c.execute("truncate ai_results, human_cart, human_newsvendor, human_bakery restart identity")
