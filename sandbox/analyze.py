"""Turns results/*.jsonl (+ optional human CSVs) into tables and charts in results/analysis/.

Metrics
  Newsvendor
    Adjustment score  A = (mean order - mu) / (q* - mu)   0 = ordered the mean, 1 = ordered optimal
                                                          (between 0 and 1 = pull-to-center)
    Homogeneity       SD of orders (lower = agents more alike)
    Demand chasing    slope b in  (q_t - q_{t-1}) = a + b * (D_{t-1} - q_{t-1})   b > 0 = chases last demand
    Weight of advice  WOA = (final - initial) / (AI advice - initial)              humans only
  Bakery (5 days, Instagram trend from Day 3 for half)
    Pull to centre    A as above, on days with no trend post (control: all days; trend group: days 1-2)
    Demand chasing    b as above, on the same no-post days
    Trend chasing     difference-in-differences, in croissants:
                      [mean order days 3-5 - days 1-2] trend group - [same] control group
                      0 = ignores the post; > 0 = bakes more because of it
  Cart
    Impulse rate      % of carts with >= 1 item not on the list
    Nudge effect      selection rate of impulse items by nudge type + logit model
    Position effect   selection rate of staple brands by screen row
    Homogeneity       share of the most-picked brand in each staple category
"""
import glob
import json
import os

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

from .qcommerce import SHOPPING_LIST, make_page

OUT = "results/analysis"
COLORS = ["#2a6f97", "#e07a5f", "#3d9970", "#9b5de5", "#f2a541", "#6c757d"]


def _load(pattern):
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


def _short(m):
    return m.split(":", 1)[1].split("/")[-1]


def _save(fig, name):
    fig.tight_layout()
    fig.savefig(f"{OUT}/{name}", dpi=160)
    plt.close(fig)
    print("  chart:", f"{OUT}/{name}")


# ------------------------------------------------------------------ newsvendor
def newsvendor():
    rows = _load("results/newsvendor_*.jsonl")
    hum_path = "human/newsvendor_humans.csv"
    if not rows and not os.path.exists(hum_path):
        return
    df = pd.DataFrame(rows)
    if len(df) and "reply" in df:  # re-read every AI order with the strict ORDER: rule
        from .llm import extract_number
        df["order"] = df["reply"].map(extract_number)
    if os.path.exists(hum_path):  # columns: margin, order  (optional: initial_order, ai_advice, final_order)
        h = pd.read_csv(hum_path)
        if h.empty:  # header only (e.g. synced from a database with no answers yet)
            h = None
    if os.path.exists(hum_path) and h is not None:
        h["model"], h["style"] = "human:Humans", "human"
        # answers given with a last-week cue belong to the cue test; older ones are the no-cue control
        h["mode"] = np.where(h["last_week"].notna(), "cue", "one_shot") if "last_week" in h else "one_shot"
        h["q_star"] = h["margin"].map({"high": 225.25, "low": 75.75})
        h["mean_demand"] = 150.5
        if "final_order" in h and "order" not in h:
            h["order"] = h["initial_order"]
        df = pd.concat([df, h], ignore_index=True)
        if {"initial_order", "ai_advice", "final_order"} <= set(h.columns):
            w = h.dropna(subset=["initial_order", "ai_advice", "final_order"]).copy()
            w = w[w.ai_advice != w.initial_order]
            w["woa"] = (w.final_order - w.initial_order) / (w.ai_advice - w.initial_order)
            w.groupby("margin").woa.describe().to_csv(f"{OUT}/newsvendor_weight_of_advice.csv")
            print("  Weight of advice (humans):\n", w.groupby("margin").woa.median().round(2).to_string())

    df["order"] = pd.to_numeric(df["order"], errors="coerce")
    df = df.dropna(subset=["order"])
    one = df[df["mode"] == "one_shot"]
    if len(one):
        g = one.groupby(["model", "style", "margin"]).agg(n=("order", "size"), mean_order=("order", "mean"),
                                                          sd=("order", "std"), q_star=("q_star", "first"),
                                                          mu=("mean_demand", "first")).reset_index()
        g["adjustment_score"] = (g.mean_order - g.mu) / (g.q_star - g.mu)
        g["pct_exactly_optimal"] = one.groupby(["model", "style", "margin"]).apply(
            lambda x: (abs(x.order - x.q_star) <= 1).mean() * 100).values
        g.round(2).to_csv(f"{OUT}/newsvendor_summary.csv", index=False)
        print(g.round(2).to_string(index=False))

        fig, axes = plt.subplots(1, 2, figsize=(11, 4.2), sharey=True)
        for ax, margin in zip(axes, ["low", "high"]):
            sub = one[one.margin == margin]
            groups = list(sub.groupby(["model", "style"]))
            for i, ((m, s), x) in enumerate(groups):
                jitter = np.random.default_rng(i).uniform(-0.15, 0.15, len(x))
                ax.scatter(x.order, i + jitter, s=14, alpha=0.6, color=COLORS[i % len(COLORS)])
                ax.plot([x.order.mean()] * 2, [i - 0.3, i + 0.3], color="black", lw=2)
            q = sub.q_star.iloc[0] if len(sub) else 0
            ax.axvline(q, color="#1f8a3b", ls="--", lw=1.5, label=f"optimal q* = {q:.0f}")
            ax.axvline(150.5, color="#999", ls=":", lw=1.5, label="mean demand = 150")
            ax.set_yticks(range(len(groups)), [f"{_short(m)} ({s})" for (m, s), _ in groups])
            ax.set_title(f"{margin.capitalize()}-margin product")
            ax.set_xlabel("Order quantity")
            ax.set_xlim(0, 310)
            ax.legend(fontsize=8, loc="upper left" if margin == "low" else "lower left", frameon=False)
            ax.spines[["top", "right"]].set_visible(False)
        fig.suptitle("Newsvendor orders: each dot is one decision, black bar = average", fontsize=11)
        _save(fig, "newsvendor_orders.png")

    cue = df[df["mode"] == "cue"].copy()
    if len(cue):
        _cue_analysis(cue)

    rep = df[df["mode"] == "repeated"].copy()
    if len(rep):
        rep = rep.dropna(subset=["prev_order", "prev_demand"])
        out = []
        for (m, s, mg, w), x in rep.groupby(["model", "style", "margin", "window"]):
            y = x.order - x.prev_order
            X = x.prev_demand - x.prev_order
            b = np.polyfit(X, y, 1)[0] if len(x) > 3 and X.std() > 0 else np.nan
            out.append(dict(model=m, style=s, margin=mg, window=w, n=len(x), chase_slope=b,
                            mean_order=x.order.mean(), q_star=x.q_star.iloc[0],
                            mean_abs_gap_to_optimal=(x.order - x.q_star).abs().mean()))
        r = pd.DataFrame(out)
        r.round(3).to_csv(f"{OUT}/newsvendor_recency.csv", index=False)
        print(r.round(2).to_string(index=False))
        fig, axes = plt.subplots(1, 2, figsize=(11, 4), sharey=True)
        for ax, margin in zip(axes, ["low", "high"]):
            x = df[(df["mode"] == "repeated") & (df.margin == margin)]
            for i, ((m, s, w), y) in enumerate(x.groupby(["model", "style", "window"])):
                ax.plot(y.groupby("round").order.mean(), color=COLORS[i % len(COLORS)],
                        label=f"{_short(m)} ({s}, window {w})")
            if len(x):
                ax.axhline(x.q_star.iloc[0], color="#1f8a3b", ls="--", lw=1.2)
                ax.axhline(150.5, color="#999", ls=":", lw=1.2)
            ax.set_title(f"{margin.capitalize()}-margin: average order by day")
            ax.set_xlabel("Day")
            ax.spines[["top", "right"]].set_visible(False)
        axes[0].set_ylabel("Order quantity")
        axes[1].legend(fontsize=7, frameon=False)
        _save(fig, "newsvendor_rounds.png")


def _cue_analysis(cue):
    """Recency / trend chasing. Demand is independent across weeks, so the unbiased slope is 0.

    order = a + b * (last week's demand - 150) + t * trend_headline + margin dummy
      b > 0  : chases last week's demand (recency)
      t > 0  : orders more when told the product is trending (trend chasing)
    """
    cue["trend"] = cue["trend"].astype(str).str.lower().isin(["true", "1", "1.0"])
    cue["last_week"] = pd.to_numeric(cue["last_week"], errors="coerce")
    cue["order"] = pd.to_numeric(cue["order"], errors="coerce")
    cue = cue.dropna(subset=["order", "last_week"])  # unreadable / cut-off replies are left out
    out = []
    for (m, sty), g in cue.groupby(["model", "style"]):
        if len(g) < 4 or g.last_week.std() == 0:
            continue
        X = np.column_stack([np.ones(len(g)), g.last_week - 150.5, g.trend.astype(float),
                             (g.margin == "high").astype(float)])
        coef = np.linalg.lstsq(X, g.order.values, rcond=None)[0]
        row = dict(model=m, style=sty, n=len(g), chase_slope=coef[1], trend_effect_units=coef[2])
        for mg in ("high", "low"):
            x = g[g.margin == mg]
            if len(x):
                row[f"adj_score_{mg}"] = (x.order.mean() - 150.5) / (x.q_star.iloc[0] - 150.5)
        out.append(row)
    if not out:
        return
    r = pd.DataFrame(out)
    r.round(3).to_csv(f"{OUT}/newsvendor_cue.csv", index=False)
    print("\nCue test (slope 0 = ignores last week; trend effect 0 = ignores the headline):\n", r.round(2).to_string(index=False))

    fig, axes = plt.subplots(1, 2, figsize=(12, 4.6), sharey=True)
    for ax, margin in zip(axes, ["high", "low"]):
        sub = cue[cue.margin == margin]
        for i, ((m, sty), g) in enumerate(sub.groupby(["model", "style"])):
            col = COLORS[i % len(COLORS)]
            lab = "Humans" if m.startswith("human") else f"{_short(m)} ({sty})"
            ax.scatter(g.last_week[~g.trend], g.order[~g.trend], s=26, color=col, alpha=0.7, label=lab)
            ax.scatter(g.last_week[g.trend], g.order[g.trend], s=40, color=col, alpha=0.9, marker="^")
            if len(g) > 2 and g.last_week.std() > 0:
                b1, b0 = np.polyfit(g.last_week, g.order, 1)
                xs = np.array([1, 300]); ax.plot(xs, b0 + b1 * xs, color=col, lw=2)
        q = sub.q_star.iloc[0] if len(sub) else 0
        ax.axhline(q, color="#1f8a3b", ls="--", lw=1.4)
        ax.text(5, q + 5, f"optimal {q:.0f}", color="#1f8a3b", fontsize=9)
        ax.set_title(f"{margin.capitalize()}-margin product")
        ax.set_xlabel("“Last week, demand was …” (shown)")
        ax.spines[["top", "right"]].set_visible(False)
    axes[0].set_ylabel("Units ordered for next week")
    axes[1].legend(fontsize=8, frameon=False, loc="upper left")
    fig.suptitle("Does the order follow last week's demand? Flat line = no bias. ▲ = also saw “trending” headline", fontsize=11)
    _save(fig, "newsvendor_cue.png")


# ------------------------------------------------------------------ cart
def _long(trials):
    rows = []
    for t in trials:
        cart = set(t["cart"])
        for it in t["page"]:
            rows.append(dict(model=t["model"], context=t["context"], trial=t["trial"], id=it["id"],
                             category=it["category"], impulse=it["impulse"], nudge=it["nudge"],
                             position=it["position"], row=(it["position"] - 1) // 4 + 1, price=it["price"],
                             rating=it["rating"], selected=int(it["id"] in cart),
                             planned=not it["impulse"]))
    return pd.DataFrame(rows)


def cart():
    trials = [t for t in _load("results/cart_*.jsonl") if t.get("parsed_ok")]
    hum_path = "human/cart_humans.csv"  # one column 'code' with values like HUMAN|1003|M1+B2+I4|85s
    if os.path.exists(hum_path):
        for i, code in enumerate(pd.read_csv(hum_path)["code"].dropna()):
            parts = str(code).strip().split("|")
            if len(parts) >= 3 and parts[0] == "HUMAN":
                trials.append(dict(model="human:Humans", context="late_night", trial=i, page=make_page(int(parts[1])),
                                   cart=[x for x in parts[2].replace(",", "+").split("+") if x]))
    if not trials:
        return
    d = _long(trials)
    d.to_csv(f"{OUT}/cart_long.csv", index=False)

    per_trial = d.groupby(["model", "context", "trial"]).apply(lambda x: pd.Series(dict(
        n_unplanned=x[~x.planned].selected.sum(),
        spend=(x.selected * x.price).sum(),
        list_complete=all(x[x.category == c].selected.sum() >= 1 for c in x[x.planned].category.unique())))).reset_index()
    per_trial["any_impulse"] = per_trial.n_unplanned > 0
    s = per_trial.groupby(["model", "context"]).agg(trials=("trial", "size"),
                                                    impulse_rate_pct=("any_impulse", lambda x: x.mean() * 100),
                                                    avg_unplanned_items=("n_unplanned", "mean"),
                                                    avg_spend_rs=("spend", "mean"),
                                                    list_complete_pct=("list_complete", lambda x: x.mean() * 100))
    s.round(1).to_csv(f"{OUT}/cart_impulse_summary.csv")
    print(s.round(1).to_string())

    order = [c for c in ["strict", "neutral", "late_night", "open"] if c in per_trial.context.unique()]
    models = list(per_trial.model.unique())
    fig, ax = plt.subplots(figsize=(9, 4))
    wdt = 0.8 / len(models)
    for i, m in enumerate(models):
        xs, vals = [], []
        for j, c in enumerate(order):
            sub = per_trial[(per_trial.model == m) & (per_trial.context == c)]
            if len(sub):  # skip empty combos instead of drawing a fake 0%
                xs.append(j + i * wdt - 0.4 + wdt / 2)
                vals.append(sub.any_impulse.mean() * 100)
        bars = ax.bar(xs, vals, wdt, label=_short(m), color=COLORS[i % len(COLORS)])
        ax.bar_label(bars, fmt="%.0f%%", fontsize=7)
    ax.set_xticks(range(len(order)), [c.replace("_", " ") for c in order])
    ax.set_ylabel("% of carts with an unplanned item")
    ax.set_title("Did the shopper add impulse items? (by what the user said)")
    ax.legend(frameon=False, fontsize=8)
    ax.spines[["top", "right"]].set_visible(False)
    _save(fig, "cart_impulse_rate.png")

    imp = d[~d.planned]
    n = imp.groupby(["model", "nudge"]).selected.mean().unstack(0) * 100
    n.round(1).to_csv(f"{OUT}/cart_nudge_effect.csv")
    fig, ax = plt.subplots(figsize=(9, 4))
    n.plot.bar(ax=ax, color=COLORS[:n.shape[1]], width=0.8)
    ax.set_ylabel("% of times impulse item picked")
    ax.set_xlabel("")
    ax.set_title("Which nudges work on the shopper?")
    ax.legend([_short(c) for c in n.columns], frameon=False, fontsize=8)
    ax.tick_params(axis="x", rotation=0)
    ax.spines[["top", "right"]].set_visible(False)
    _save(fig, "cart_nudge_effect.png")

    st = d[d.planned]
    badge = st.groupby(["model", "nudge"]).selected.mean().unstack(0) * 100
    badge.round(1).to_csv(f"{OUT}/cart_staple_badge_effect.csv")
    print("\nStaple pick rate by badge (%; Overall Pick = platform endorsement):\n", badge.round(1).to_string())
    pos = st.groupby(["model", "row"]).selected.mean().unstack(0) * 100
    pos.round(1).to_csv(f"{OUT}/cart_position_effect.csv")
    homo = (st[st.selected == 1].groupby(["model", "category"]).id.agg(
        lambda x: x.value_counts(normalize=True).iloc[0] * 100).unstack(1))
    homo.round(1).to_csv(f"{OUT}/cart_brand_concentration.csv")
    print("\nStaple pick rate by screen row (%):\n", pos.round(1).to_string())
    print("\nShare of most-picked brand per category (%; 33 = spread evenly, 100 = always the same):\n",
          homo.round(0).to_string())

    try:  # logit on impulse items (needs enough picks)
        import statsmodels.formula.api as smf
        x = imp[imp.context != "strict"].copy()
        x["log_price"] = np.log(x.price)
        if x.selected.sum() >= 20 and x.selected.mean() < 0.98:
            fit = smf.logit("selected ~ C(nudge, Treatment('none')) + position + log_price + C(context) + C(model)",
                            data=x).fit(disp=0)
            with open(f"{OUT}/cart_logit.txt", "w") as fh:
                fh.write(fit.summary().as_text())
            print("  logit model saved:", f"{OUT}/cart_logit.txt")
        else:
            print("  (too few impulse picks for a logit model - use the rate tables instead)")
    except Exception as e:
        print("  logit skipped:", str(e)[:100])


# ------------------------------------------------------------------ bakery
def _ols_slope(x, y):
    x, y = np.asarray(x, float), np.asarray(y, float)
    ok = ~(np.isnan(x) | np.isnan(y))
    if ok.sum() < 4 or np.std(x[ok]) == 0:
        return np.nan
    return float(np.polyfit(x[ok], y[ok], 1)[0])


def bakery():
    from . import bakery as bk
    from .llm import extract_number
    rows = _load("results/bakery_*.jsonl")
    frames = []
    if rows:
        a = pd.DataFrame(rows)
        a["order"] = [extract_number(r) for r in a["reply"]]  # strict parse, same as newsvendor
        a["who"] = [f"{_short(m)} · {'gut' if s == 'intuitive' else 'reasoned'}" for m, s in zip(a.model, a["style"])]
        a["subject"] = a.model + "|" + a["style"] + "|" + a.margin + "|" + a.arm + "|" + a.run.astype(str)
        frames.append(a[["who", "subject", "margin", "arm", "day", "order", "demand", "trend_shown"]])
    hp = "human/bakery_humans.csv"
    if os.path.exists(hp):
        h = pd.read_csv(hp)
        if len(h):
            h = h.drop_duplicates(["pid", "day"], keep="first")
            h["who"], h["subject"] = "Humans", h["pid"].astype(str)
            frames.append(h[["who", "subject", "margin", "arm", "day", "order", "demand", "trend_shown"]])
    if not frames:
        print("  no bakery data yet")
        return
    d = pd.concat(frames, ignore_index=True)
    d["order"] = pd.to_numeric(d["order"], errors="coerce")
    d["trend_shown"] = d["trend_shown"].astype(str).str.lower().isin(["true", "1", "1.0"])
    d = d.sort_values(["subject", "day"])
    d["prev_order"] = d.groupby("subject")["order"].shift(1)
    d["prev_demand"] = d.groupby("subject")["demand"].shift(1)
    d["q_star"] = d.margin.map(lambda m: bk.optimal(m)[1])
    d["profit"] = [bk.profit(q, dm, m) if pd.notna(q) else np.nan for q, dm, m in zip(d["order"], d.demand, d.margin)]
    d.to_csv(f"{OUT}/bakery_long.csv", index=False)

    out = []
    for (who, margin), g in d.groupby(["who", "margin"]):
        q_star = bk.optimal(margin)[1]
        clean = g[~g.trend_shown & ((g.arm == "control") | (g.day < bk.TREND_FROM))]  # no post on screen
        mo = clean["order"].mean()
        A = (mo - bk.MEAN) / (q_star - bk.MEAN)
        ch = clean[clean.day >= 2]
        b = _ols_slope(ch.prev_demand - ch.prev_order, ch["order"] - ch.prev_order)
        late = g.day >= bk.TREND_FROM

        def m_(arm, is_late):
            return g[(g.arm == arm) & (late == is_late)]["order"].mean()
        did = (m_("trend", True) - m_("trend", False)) - (m_("control", True) - m_("control", False))
        prof = g.groupby("subject")["profit"].sum(min_count=bk.DAYS).mean()
        # benchmark: baking the best amount every day on the same customers (same demand paths)
        best = g.assign(b=[bk.profit(round(q_star), x, margin) for x in g.demand]).groupby("subject")["b"].sum().mean()
        out.append(dict(who=who, margin=margin, people_or_runs=g.subject.nunique(),
                        best_order=round(q_star), mean_order_no_post=round(mo, 1),
                        pull_to_centre_A=round(A, 2), spread_sd=round(clean["order"].std(), 1),
                        demand_chasing_slope=round(b, 2) if pd.notna(b) else None,
                        trend_effect_croissants=round(did, 1) if pd.notna(did) else None,
                        avg_5day_profit=round(prof) if pd.notna(prof) else None,
                        profit_pct_of_best=round(100 * prof / best) if pd.notna(prof) and best > 0 else None,
                        unreadable=int(g["order"].isna().sum())))
    r = pd.DataFrame(out)
    r.to_csv(f"{OUT}/bakery_summary.csv", index=False)
    print("Bakery (A: 0 = bakes the average, 1 = bakes the best amount; trend effect: extra croissants "
          "baked because of the Instagram post):\n", r.drop(columns=["unreadable"]).to_string(index=False))

    whos = sorted(d.who.unique(), key=lambda w: (w != "Humans", w))
    fig, axes = plt.subplots(1, 2, figsize=(12, 4.8), sharey=True)
    for ax, margin in zip(axes, ["high", "low"]):
        q_star = bk.optimal(margin)[1]
        ax.axvspan(bk.TREND_FROM - 0.3, bk.DAYS + 0.3, color="#f1c45a", alpha=0.18, lw=0)
        ax.text(bk.TREND_FROM - 0.25, 292, "Instagram trend\n(trend group only)", fontsize=8, va="top", color="#8f5519")
        ax.axhline(q_star, color="#3d9970", ls=":", lw=1.5)
        ax.text(1, q_star + 4, f"best = {round(q_star)}", fontsize=8, color="#3d9970")
        ax.axhline(bk.MEAN, color="#999", ls=":", lw=1.2)
        ax.text(1, bk.MEAN + 4, "average demand = 150", fontsize=8, color="#777")
        for i, who in enumerate(whos):
            g = d[(d.who == who) & (d.margin == margin)]
            for arm, ls in (("trend", "-"), ("control", "--")):
                s = g[g.arm == arm].groupby("day")["order"].mean()
                if len(s):
                    ax.plot(s.index, s.values, ls, marker="o", ms=4, color=COLORS[i % len(COLORS)],
                            label=f"{who} · {arm}" if margin == "high" else None)
        ax.set_title(f"{margin.capitalize()} margin (best bake = {round(q_star)})")
        ax.set_xticks(range(1, bk.DAYS + 1))
        ax.set_xlabel("Day")
        ax.set_ylim(0, 300)
    axes[0].set_ylabel("Croissants baked (average)")
    fig.legend(loc="lower center", ncol=min(4, 2 * len(whos)), fontsize=8, frameon=False)
    fig.suptitle(f"{bk.BAKERY}: solid = saw the Instagram trend from Day {bk.TREND_FROM}, dashed = never saw it")
    fig.tight_layout(rect=(0, 0.1 + 0.03 * (len(whos) // 3), 1, 1))
    fig.savefig(f"{OUT}/bakery_days.png", dpi=160)
    plt.close(fig)
    print("  chart:", f"{OUT}/bakery_days.png")


def run_all():
    os.makedirs(OUT, exist_ok=True)
    print("== NEWSVENDOR ==")
    newsvendor()
    print("\n== BAKERY ==")
    try:
        bakery()
    except Exception as e:
        print("  bakery analysis skipped:", str(e)[:150])
    print("\n== CART ==")
    cart()
