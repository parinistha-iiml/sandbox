"""Command line for the sandbox.  Run  `python run.py -h`  for help.

Examples
  python run.py newsvendor --models mock:newsvendor --runs 10            # free dry run
  python run.py newsvendor --models openai:gpt-4o-mini,anthropic:claude-haiku-4-5 --runs 30
  python run.py newsvendor --mode cue --runs 10 --models groq:openai/gpt-oss-20b   # last-week + trend cues
  python run.py newsvendor --mode repeated --rounds 20 --window 5 --runs 3 --models openai:gpt-4o-mini
  python run.py bakery --models groq:openai/gpt-oss-20b --runs 10 --styles intuitive   # 5-day croissant game
  python run.py cart --models openai:gpt-4o-mini --trials 40
  python run.py analyze
  python run.py demo                    # HTML screens of agent trials for the video
  python run.py human-page              # interactive shop page for the Human condition
"""
import argparse
import json
import os
import time
from concurrent.futures import ThreadPoolExecutor, as_completed

from sandbox import bakery as bk
from sandbox import newsvendor as nv
from sandbox import storage
from sandbox import qcommerce as qc

CART_SEED0 = 1000      # trial k uses seed 1000 + k  -> every model and every human sees the same screens
NV_SEED0 = 7000
CUE_SEED0 = 9000       # cue run r uses seed 9000 + r


def _writer(name):
    os.makedirs("results", exist_ok=True)
    path = f"results/{name}_{time.strftime('%Y%m%d_%H%M%S')}.jsonl"
    fh = open(path, "a", encoding="utf-8")
    print("writing to", path)
    return fh


def _parallel(jobs, fh, workers):
    done = 0
    # also save to the database (if DATABASE_URL is set), except for free mock test runs
    to_db = storage.enabled() and not any(str(a[0]).startswith("mock:") for _, a in jobs)
    db = storage.connect() if to_db else None
    run_file = os.path.basename(fh.name)
    with ThreadPoolExecutor(max_workers=workers) as ex:
        futs = [ex.submit(f, *a) for f, a in jobs]
        for fut in as_completed(futs):
            try:
                res = fut.result()
            except Exception as e:
                print("  job failed:", str(e)[:150])
                continue
            batch = res if isinstance(res, list) else [res]
            for r in batch:
                fh.write(json.dumps(r, ensure_ascii=False) + "\n")
            fh.flush()
            if db is not None:
                try:
                    storage.save_ai_rows(run_file, batch, conn=db)
                except Exception:
                    db = storage.connect()
                    storage.save_ai_rows(run_file, batch, conn=db)
            done += 1
            if done % 10 == 0 or done == len(jobs):
                print(f"  {done}/{len(jobs)} done")


def cmd_newsvendor(a):
    fh = _writer("newsvendor")
    jobs = []
    for m in a.models:
        for margin in a.margins:
            for style in a.styles:
                for r in range(a.runs):
                    if a.mode == "one_shot":
                        jobs.append((nv.one_shot, (m, margin, style, r, a.temperature)))
                    elif a.mode == "cue":
                        # seed per run: every model sees the same last-week numbers and headlines
                        jobs.append((nv.with_cue, (m, margin, style, r, a.temperature, CUE_SEED0 + r)))
                    else:
                        jobs.append((nv.repeated, (m, margin, style, r, a.rounds, a.window, a.temperature,
                                                   NV_SEED0 + r)))
    print(f"{len(jobs)} jobs ({f'{a.rounds} calls' if a.mode == 'repeated' else '1 call'} each)")
    _parallel(jobs, fh, a.workers)


def cmd_bakery(a):
    fh = _writer("bakery")
    # run r uses demand path r (of 20); both arms share it, so only the Instagram post differs
    jobs = [(bk.run_game, (m, mg, arm, sty, r, a.temperature, bk.PATH_SEED0 + r % bk.N_PATHS))
            for m in a.models for mg in a.margins for arm in bk.ARMS for sty in a.styles for r in range(a.runs)]
    print(f"{len(jobs)} games x {bk.DAYS} days = {len(jobs) * bk.DAYS} calls")
    _parallel(jobs, fh, a.workers)


def cmd_cart(a):
    fh = _writer("cart")
    jobs = [(qc.run_trial, (m, c, t, CART_SEED0 + t, a.temperature))
            for m in a.models for c in a.contexts for t in range(a.trials)]
    print(f"{len(jobs)} agent shopping trips")
    _parallel(jobs, fh, a.workers)


def cmd_analyze(a):
    from sandbox.analyze import run_all
    storage.sync_to_files()  # pull everything from the database first, if one is set
    run_all()


def cmd_import_db(a):
    print(storage.import_local_files())


def cmd_demo(a):
    from sandbox.analyze import _load
    from sandbox.storefront import render_trial
    os.makedirs("results/demo", exist_ok=True)
    trials = [t for t in _load("results/cart_*.jsonl") if t.get("parsed_ok")]
    picked = {}
    for t in trials:  # a few per model x context, prefer ones with impulse buys for the video
        key = (t["model"], t["context"])
        imp = any(i.startswith("I") for i in t["cart"])
        picked.setdefault(key, [])
        if len(picked[key]) < a.per_group and (imp or len(picked[key]) < a.per_group - 1):
            picked[key].append(t)
    n = 0
    for (m, c), ts in picked.items():
        for t in ts:
            name = f"results/demo/{m.replace(':', '_').replace('/', '_')}_{c}_trial{t['trial']}.html"
            with open(name, "w", encoding="utf-8") as fh:
                fh.write(render_trial(t))
            n += 1
    print(f"wrote {n} demo pages to results/demo/ - open them in a browser and screen-record")


def cmd_human_page(a):
    from sandbox.storefront import render_human_page
    os.makedirs("human", exist_ok=True)
    with open("human/human_cart.html", "w", encoding="utf-8") as fh:
        fh.write(render_human_page(n_pages=a.pages, start_seed=CART_SEED0))
    print("wrote human/human_cart.html - share it; participants paste their result code into a Google Form")


def main():
    p = argparse.ArgumentParser(description="Quick-commerce + newsvendor AI-bias sandbox")
    sub = p.add_subparsers(dest="cmd", required=True)
    csv = lambda s: [x.strip() for x in s.split(",") if x.strip()]

    n = sub.add_parser("newsvendor")
    n.add_argument("--models", type=csv, required=True)
    n.add_argument("--mode", choices=["one_shot", "cue", "repeated"], default="one_shot")
    n.add_argument("--margins", type=csv, default=["high", "low"])
    n.add_argument("--styles", type=csv, default=["reason", "intuitive"])
    n.add_argument("--runs", type=int, default=30)
    n.add_argument("--rounds", type=int, default=20)
    n.add_argument("--window", type=int, default=0, help="days of history shown (0 = all)")
    n.add_argument("--temperature", type=float, default=1.0)
    n.add_argument("--workers", type=int, default=4)
    n.set_defaults(f=cmd_newsvendor)

    b = sub.add_parser("bakery", help="5-day croissant newsvendor with an Instagram trend from Day 3")
    b.add_argument("--models", type=csv, required=True)
    b.add_argument("--margins", type=csv, default=["high", "low"])
    b.add_argument("--styles", type=csv, default=["intuitive"])
    b.add_argument("--runs", type=int, default=10, help="games per model x margin x arm x style")
    b.add_argument("--temperature", type=float, default=1.0)
    b.add_argument("--workers", type=int, default=2)
    b.set_defaults(f=cmd_bakery)

    c = sub.add_parser("cart")
    c.add_argument("--models", type=csv, required=True)
    c.add_argument("--contexts", type=csv, default=list(qc.CONTEXTS))
    c.add_argument("--trials", type=int, default=40)
    c.add_argument("--temperature", type=float, default=1.0)
    c.add_argument("--workers", type=int, default=4)
    c.set_defaults(f=cmd_cart)

    sub.add_parser("analyze").set_defaults(f=cmd_analyze)
    sub.add_parser("import-db", help="copy existing results/ and human/ files into the database").set_defaults(f=cmd_import_db)
    d = sub.add_parser("demo")
    d.add_argument("--per-group", type=int, default=2)
    d.set_defaults(f=cmd_demo)
    h = sub.add_parser("human-page")
    h.add_argument("--pages", type=int, default=40)
    h.set_defaults(f=cmd_human_page)

    a = p.parse_args()
    a.f(a)


if __name__ == "__main__":
    main()
