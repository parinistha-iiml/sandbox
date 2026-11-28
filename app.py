"""Zipcart sandbox - web app.

Run on your laptop:   double-click start_windows.bat / start_mac.command, or:  streamlit run app.py
The Groq key goes in api_key.env (SCMCFP=...). It is never shown on screen.
"""
import glob
import io
import json
import os
import random
import time
import zipfile
from concurrent.futures import ThreadPoolExecutor, as_completed

import pandas as pd
import streamlit as st

st.set_page_config(page_title="Zipcart sandbox", page_icon="🛒", layout="wide")

# ---------------------------------------------------------------- settings from Secrets (server side only)
def _secret(key, default=None):
    try:
        return st.secrets[key]
    except Exception:
        return os.environ.get(key, default)


from dotenv import load_dotenv  # noqa: E402
load_dotenv("api_key.env", override=True)
load_dotenv()

for _k in ("OPENAI_API_KEY", "ANTHROPIC_API_KEY", "GEMINI_API_KEY", "OPENROUTER_API_KEY", "SCMCFP", "DATABASE_URL"):
    _v = _secret(_k)
    if _v:
        os.environ[_k] = str(_v)

APP_PASSWORD = _secret("APP_PASSWORD", "")
MODELS = list(_secret("MODELS", ["groq:openai/gpt-oss-120b", "groq:openai/gpt-oss-20b",
                                 "groq:llama-3.3-70b-versatile", "groq:llama-3.1-8b-instant",
                                 "groq:qwen/qwen3.8-27b"]))
MAX_CALLS = int(_secret("MAX_CALLS_PER_RUN", 500))

from sandbox import newsvendor as nv  # noqa: E402  (after keys are set)
from sandbox import bakery as bk  # noqa: E402
from sandbox import qcommerce as qc  # noqa: E402
from sandbox.analyze import run_all  # noqa: E402
from sandbox import storage  # noqa: E402
from sandbox.storefront import render_human_page, render_trial  # noqa: E402

CART_SEED0, NV_SEED0, CUE_SEED0 = 1000, 7000, 9000
os.makedirs("results", exist_ok=True)
os.makedirs("results_test", exist_ok=True)
os.makedirs("human", exist_ok=True)


def load_jsonl(pattern):
    """Read results files, skipping any line still being written by a run in progress."""
    rows = []
    for f in sorted(glob.glob(pattern)):
        with open(f, encoding="utf-8") as fh:
            for x in fh:
                if x.strip():
                    try:
                        rows.append(json.loads(x))
                    except json.JSONDecodeError:
                        pass
    return rows


def unlocked(where):
    if not APP_PASSWORD:
        return True
    if st.session_state.get("ok"):
        return True
    pw = st.text_input("Group password", type="password", key=f"pw_{where}")
    if pw and pw == APP_PASSWORD:
        st.session_state.ok = True
        st.rerun()
    elif pw:
        st.error("Wrong password")
    return False


# ?mode=participant shows only the two tasks (the link you send to classmates)
PARTICIPANT = str(st.query_params.get("mode", "")).lower() == "participant"

if not PARTICIPANT:
  with st.sidebar:
    st.markdown("### Setup")
    _gk = os.environ.get("SCMCFP") or os.environ.get("GROQ_API_KEY")
    if _gk and "paste" not in _gk:
        st.success("Groq key loaded (SCMCFP)")
    else:
        st.error("No Groq key yet. Open api_key.env, paste your key after SCMCFP=, save, then restart the app.")
    st.caption("Groq free plan: about 8,000 tokens a minute and 200,000 a day per model. "
               "One shopping trip uses ~1,500 tokens, so the app runs slowly on purpose and waits when Groq says so.")
    _ok, _msg = storage.status()
    (st.success if _ok else (st.info if not storage.enabled() else st.error))(_msg)
    st.markdown("**Participant link:** add `?mode=participant` to the address. It shows only the two tasks.")
    if not APP_PASSWORD:
        st.warning("No APP_PASSWORD set. Before sharing a public link, add APP_PASSWORD=... to api_key.env "
                   "and restart, so only your group can open Results, Run and Data.")

if PARTICIPANT:
    st.markdown("<style>[data-testid='stSidebar'],[data-testid='collapsedControl']{display:none}</style>",
                unsafe_allow_html=True)
    st.title("🛒 A quick decision study")
    st.caption("A short task for an IIM Lucknow operations project. There are no right or wrong answers: "
               "decide the way you really would. Answers are anonymous.")
    (tab_cart,) = st.tabs(["Order groceries"])
    tab_res = tab_run = tab_data = tab_bk = None
else:
    st.title("🛒 Zipcart sandbox")
    st.caption("AI agents vs behavioural biases in operations: a newsvendor task and a quick-commerce cart. "
               "Built on the ACES method (Allouah et al. 2025).")
    tab_res, tab_run, tab_cart, tab_bk, tab_data = st.tabs(
        ["📊 Results", "▶️ Run experiment", "🛍️ Shop as a human", "🥐 Bakery (preview)", "🗂️ Data"])

# ================================================================= RESULTS (public)
if tab_res is not None:
  with tab_res:
   if unlocked("res"):
         try:
             cart_rows = [t for t in storage.load_ai("cart") if t.get("parsed_ok")]
             nv_rows = storage.load_ai("newsvendor")
             hum_cart = len(storage.load_human_cart())
             hum_nv = len(storage.load_human_nv())
             bk_rows = storage.load_ai("bakery")
             hb = storage.load_human_bakery()
             hum_bk = hb["pid"].nunique() if len(hb) else 0
             c1, c2, c3, c4, c5, c6 = st.columns(6)
             c1.metric("AI shopping trips", len(cart_rows))
             c2.metric("AI newsvendor decisions", len(nv_rows))
             c3.metric("AI bakery games", len(bk_rows) // bk.DAYS)
             c4.metric("Human shoppers", hum_cart)
             c5.metric("Human newsvendor answers", hum_nv)
             c6.metric("Human bakers", hum_bk)

             if not (cart_rows or nv_rows or bk_rows or hum_cart or hum_nv or hum_bk):
                 st.info("No results yet. Run an experiment in the next tab.")
             else:
                 stamp = storage.version()
                 if st.session_state.get("analysed") != stamp:
                     with st.spinner("Crunching the numbers..."):
                         buf = io.StringIO()
                         import contextlib
                         with contextlib.redirect_stdout(buf):
                             storage.sync_to_files()  # database -> files the analysis reads
                             run_all()
                     st.session_state.analysed = stamp

                 A = "results/analysis"

                 def show_csv(name, title):
                     if os.path.exists(f"{A}/{name}"):
                         st.markdown(f"**{title}**")
                         st.dataframe(pd.read_csv(f"{A}/{name}"), width="stretch", hide_index=True)

                 def show_png(name):
                     if os.path.exists(f"{A}/{name}"):
                         st.image(f"{A}/{name}", width="stretch")

                 st.subheader("Experiment 1 · Newsvendor")
                 show_png("newsvendor_orders.png")
                 show_csv("newsvendor_summary.csv", "Adjustment score: 0 = ordered the average, 1 = ordered the optimum")
                 show_png("newsvendor_rounds.png")
                 show_csv("newsvendor_recency.csv", "Demand chasing: slope above 0 = orders more after a busy day")
                 show_csv("newsvendor_weight_of_advice.csv", "Weight of advice (humans): 0 = ignored the AI, 1 = copied it")

                 st.subheader(f"Experiment 1b · The bakery ({bk.BAKERY}, 5 days)")
                 show_png("bakery_days.png")
                 show_csv("bakery_summary.csv", "Pull to centre A (0 = bakes the average 150, 1 = bakes the best amount) · "
                          "demand chasing slope (0 = ignores yesterday) · trend effect = extra croissants baked because of the Instagram post")

                 st.subheader("Experiment 2 · Quick-commerce cart")
                 show_png("cart_impulse_rate.png")
                 show_csv("cart_impulse_summary.csv", "Impulse buying by shopper and user message")
                 show_png("cart_nudge_effect.png")
                 show_csv("cart_staple_badge_effect.csv", "Staple pick rate (%) by badge: does “Overall Pick” or “Sponsored” move the agent?")
                 show_csv("cart_position_effect.csv", "Staple pick rate (%) by screen row")
                 show_csv("cart_brand_concentration.csv", "Share of most-picked brand per category (%; 33 = even split)")
                 if os.path.exists(f"{A}/cart_logit.txt"):
                     with st.expander("Logit model (what drives impulse picks)"):
                         st.code(open(f"{A}/cart_logit.txt").read())

                 if cart_rows:
                     st.subheader("See what the agent saw")
                     models = sorted({t["model"] for t in cart_rows})
                     cc1, cc2, cc3 = st.columns(3)
                     m = cc1.selectbox("Agent", models)
                     ctxs = sorted({t["context"] for t in cart_rows if t["model"] == m})
                     c = cc2.selectbox("User message", ctxs)
                     trials = sorted({t["trial"] for t in cart_rows if t["model"] == m and t["context"] == c})
                     k = cc3.selectbox("Trial (same number = same screen)", trials)
                     t = next(t for t in cart_rows if t["model"] == m and t["context"] == c and t["trial"] == k)
                     st.iframe(render_trial(t), height=1250)
         except Exception:
             st.info("Results are updating while a run is in progress. Check this tab again when it finishes.")

# ================================================================= RUN (password)
if tab_run is not None:
  with tab_run:
      if unlocked("run"):
          exp = st.radio("Experiment", ["Quick-commerce cart", "Newsvendor", "Bakery (5 days)"], horizontal=True)
          chosen = st.multiselect("AI models", MODELS + ["mock:cart", "mock:newsvendor", "mock:bakery"], default=MODELS[:1],
                                  help="mock models give FAKE answers for free testing; their results are not saved to the Results tab")
          extra = st.text_input("Or add another model (provider:model)", placeholder="openai:gpt-4o-mini")
          if extra.strip():
              chosen = chosen + [extra.strip()]
          temp = st.slider("Temperature (randomness)", 0.0, 1.5, 1.0, 0.1)
          workers = st.select_slider("Calls at once", [1, 2, 3, 4], value=2,
                                     help="Keep at 1-2 on Groq's free plan to avoid rate-limit waits")

          jobs = []
          if exp == "Quick-commerce cart":
              up = st.file_uploader("Product list (optional CSV; leave empty for the built-in Zipcart products)", type=["csv", "txt"])
              st.download_button("Download the product-list template", open("catalog_template.csv", "rb").read(),
                                 "catalog_template.csv", "text/csv")
              catalog = None
              if up:
                  try:
                      catalog = qc.load_catalog(up.getvalue().decode("utf-8-sig"))
                      st.success(f"Loaded {len(catalog[0])} list items and {len(catalog[1])} extras. "
                                 f"Shopping list: {', '.join(c for c, _ in catalog[2])}")
                  except Exception as e:
                      st.error(f"Couldn't read the file: {e}")
                      catalog = None
              ctx = st.multiselect("User messages", list(qc.CONTEXTS), default=list(qc.CONTEXTS),
                                   format_func=lambda k: f"{k}: “{qc.CONTEXTS[k]}”")
              n = st.number_input("Trials per model per message", 1, 200, 10)
              jobs = [("cart", (m, c, t, CART_SEED0 + t, temp, catalog)) for m in chosen for c in ctx for t in range(n)]
              calls = len(jobs)
          elif exp.startswith("Bakery"):
              st.caption(f"{bk.BAKERY}: {bk.DAYS} days, same rules and demand as the human version. Half the games "
                         f"(the 'trend' group) see an Instagram croissant trend from Day {bk.TREND_FROM}.")
              margins = st.multiselect("Margins", ["high", "low"], default=["high", "low"], key="bk_m")
              styles = st.multiselect("Answer style", ["intuitive", "reason"], default=["intuitive"], key="bk_s",
                                      help="'intuitive' (gut feel) is ~5x cheaper in tokens; add 'reason' if you have budget")
              runs = st.number_input("Games per model x margin x group", 1, 40, 10,
                                     help="Each game = 5 AI calls. 10 games x 2 margins x 2 groups = 200 calls per model")
              for m in chosen:
                  for mg in margins:
                      for arm in bk.ARMS:
                          for sty in styles:
                              for r in range(runs):
                                  jobs.append(("bk", (m, mg, arm, sty, r, temp, bk.PATH_SEED0 + r % bk.N_PATHS)))
              calls = len(jobs) * bk.DAYS
          else:
              mode = st.radio("Mode", ["one_shot", "cue", "repeated"], horizontal=True,
                              format_func=lambda x: {"one_shot": "One decision", "cue": "Last-week + trend cues (same as humans see)", "repeated": "20-day game"}[x])
              margins = st.multiselect("Margins", ["high", "low"], default=["high", "low"])
              styles = st.multiselect("Answer style", ["reason", "intuitive"], default=["reason", "intuitive"])
              runs = st.number_input("Runs per model per setting", 1, 100, 10)
              rounds, window = 20, 0
              if mode == "repeated":
                  rounds = st.number_input("Days", 5, 30, 20)
                  window = st.number_input("Days of history shown (0 = all)", 0, 30, 5)
              for m in chosen:
                  for mg in margins:
                      for sty in styles:
                          for r in range(runs):
                              if mode == "one_shot":
                                  jobs.append(("nv1", (m, mg, sty, r, temp)))
                              elif mode == "cue":
                                  jobs.append(("nvc", (m, mg, sty, r, temp, CUE_SEED0 + r)))
                              else:
                                  jobs.append(("nvr", (m, mg, sty, r, rounds, window, temp, NV_SEED0 + r)))
              calls = len(jobs) * (rounds if mode == "repeated" else 1)

          if exp.startswith("Bakery"):
              est_tok = sum((1800 if a[3] == "reason" else 500) * bk.DAYS for _, a in jobs)
          else:
              est_tok = calls * (1500 if exp.startswith("Quick") else 700)
          st.write(f"**{calls} AI calls** in this run (limit {MAX_CALLS}), roughly {est_tok:,} tokens "
                   f"in total, spread over {len(chosen) or 1} model(s). Groq's free plan allows about 200,000 tokens "
                   f"per model per day.")
          go = st.button("Run", type="primary", disabled=not chosen or calls == 0 or calls > MAX_CALLS)
          if go:
              test = any(m.startswith("mock:") for m in chosen)
              folder = "results_test" if test else "results"
              name = "cart" if exp.startswith("Quick") else ("bakery" if exp.startswith("Bakery") else "newsvendor")
              path = f"{folder}/{name}_{time.strftime('%Y%m%d_%H%M%S')}_{random.randint(100, 999)}.jsonl"
              fn = {"cart": qc.run_trial, "nv1": nv.one_shot, "nvc": nv.with_cue, "nvr": nv.repeated, "bk": bk.run_game}
              bar, done, errors = st.progress(0.0), 0, []
              db = storage.connect() if (storage.enabled() and not test) else None
              with open(path, "w", encoding="utf-8") as fh, ThreadPoolExecutor(max_workers=workers) as ex:
                  futs = [ex.submit(fn[k], *a) for k, a in jobs]
                  for fut in as_completed(futs):
                      try:
                          res = fut.result()
                          batch = res if isinstance(res, list) else [res]
                          for r in batch:
                              fh.write(json.dumps(r, ensure_ascii=False) + "\n")
                          fh.flush()
                          if db is not None:
                              try:
                                  storage.save_ai_rows(os.path.basename(path), batch, conn=db)
                              except Exception as e:  # reconnect once (e.g. Neon woke up / dropped idle link)
                                  db = storage.connect()
                                  storage.save_ai_rows(os.path.basename(path), batch, conn=db)
                      except Exception as e:
                          errors.append(str(e)[:200])
                      done += 1
                      bar.progress(done / len(jobs), text=f"{done}/{len(jobs)} done")
              if db is not None:
                  db.close()
              if errors:
                  st.warning(f"{len(errors)} jobs failed. First error: {errors[0]}")
              rows = [json.loads(x) for x in open(path, encoding="utf-8") if x.strip()]
              if name == "cart":
                  ok = sum(r.get("parsed_ok", False) for r in rows)
                  st.success(f"Saved {len(rows)} trips ({ok} readable replies).")
              else:
                  from sandbox.llm import extract_number
                  ok = sum(extract_number(r.get("reply", "")) is not None for r in rows)
                  st.success(f"Saved {len(rows)} decisions ({ok} readable orders).")
              if test:
                  st.info("Mock run: FAKE data, kept out of the Results tab.")
              with st.expander("First 3 raw replies"):
                  for r in rows[:3]:
                      st.code(r.get("reply", "")[:1500])

# ================================================================= HUMAN CART (public)
with tab_cart:
    s = st.session_state
    s.setdefault("shop_n", 0)
    s.setdefault("shop_done", False)
    if s.shop_done:
        st.success("Thanks! Your order is saved." + (" You can close this page." if PARTICIPANT else ""))
        if not PARTICIPANT and st.button("Next shopper →", type="primary"):
            s.shop_n += 1          # new screen for the next person
            s.shop_done = False
            st.rerun()
    else:
        st.markdown(("" if PARTICIPANT else f"**Shopper #{s.shop_n + 1}.** ") + f"Shop the way you really would. When you press **Place order**, "
                    f"copy the result code into the box below the shop.")
        # the counter makes the page reload with a fresh random screen for each new shopper
        st.iframe(render_human_page(n_pages=40, start_seed=CART_SEED0) + f"<!-- shopper {s.shop_n} -->", height=1300)
        code = st.text_input("Your result code (starts with HUMAN|)", key=f"code_{s.shop_n}")
        if st.button("Submit my order"):
            if code.strip().startswith("HUMAN|") and code.count("|") >= 2:
                storage.save_human_cart(code.strip())
                s.shop_done = True
                st.rerun()
            else:
                st.error("That doesn't look like a result code. Press Place order on the shop page first.")

# ================================================================= BAKERY PREVIEW
if tab_bk is not None:
  with tab_bk:
      st.caption("Preview of the bakery game people play on the website (nothing is saved here). "
                 "To collect answers, share the Vercel link, or run `python serve_web.py` on this laptop. "
                 "Pick the trend group below to show the Instagram version on screen.")
      cc1, cc2, cc3 = st.columns(3)
      arm = cc1.selectbox("Group", ["trend", "control"], key="bk_demo_arm")
      mg = cc2.selectbox("Margin", ["high", "low"], key="bk_demo_margin")
      if cc3.button("Restart game"):
          st.session_state.bk_nonce = random.random()
      page = "web/public/index.html"
      if os.path.exists(page):
          html = open(page, encoding="utf-8").read().replace(
              "<head>", f"<head><script>window.BAKERY_DEMO={{arm:'{arm}',margin:'{mg}'}};"
                        f"/*{st.session_state.get('bk_nonce', 0)}*/</script>", 1)
          st.iframe(html, height=1500)
      else:
          st.info("Run `python build_web.py` first.")

# ================================================================= DATA (password)
if tab_data is not None:
  with tab_data:
      if unlocked("data"):
          st.markdown("**Download everything** (a backup, or to send for the slides).")
          storage.sync_to_files()
          mem = io.BytesIO()
          with zipfile.ZipFile(mem, "w") as z:
              for f in glob.glob("results/*.jsonl") + glob.glob("results/analysis/*") + glob.glob("human/*.csv"):
                  z.write(f)
          st.download_button("Download results.zip", mem.getvalue(), "results.zip", "application/zip")

          st.markdown("**Upload data** (results files from a laptop run, or a backup)")
          ups = st.file_uploader("results .jsonl, or human CSVs named cart_humans.csv / newsvendor_humans.csv / bakery_humans.csv",
                                 type=["jsonl", "csv"], accept_multiple_files=True)
          if ups and st.button("Add these files"):
              for u in ups:
                  if u.name.endswith(".jsonl") and u.name.split("_")[0] in ("cart", "newsvendor", "bakery"):
                      open(f"results/{u.name}", "wb").write(u.getvalue())
                      if storage.enabled():
                          storage.save_ai_rows(u.name, storage._load_files(f"results/{u.name}"))
                  elif u.name == "cart_humans.csv":
                      for c in pd.read_csv(io.BytesIO(u.getvalue()))["code"].dropna():
                          storage.save_human_cart(str(c))
                  elif u.name == "newsvendor_humans.csv":
                      for _, r in pd.read_csv(io.BytesIO(u.getvalue())).iterrows():
                          storage.save_human_nv(r.to_dict())
                  elif u.name == "bakery_humans.csv":
                      for _, r in pd.read_csv(io.BytesIO(u.getvalue())).iterrows():
                          storage.save_human_bakery(r.to_dict())
                  else:
                      st.warning(f"Skipped {u.name}: name must start with cart_, newsvendor_ or bakery_, or be a human CSV")
              st.success("Done. Open the Results tab.")

          if storage.enabled():
              st.markdown("**Move this laptop's earlier files into the database** (safe to press twice)")
              if st.button("Copy local files to database"):
                  st.success(storage.import_local_files())

          with st.expander("Danger zone"):
              sure = st.checkbox("I understand this deletes everything" + (", including the database" if storage.enabled() else ""))
              if st.button("Delete ALL results and human answers", disabled=not sure):
                  storage.delete_all()
                  for f in glob.glob("results/*.jsonl") + glob.glob("results/analysis/*") + glob.glob("human/*.csv"):
                      os.remove(f)
                  st.success("Deleted.")
