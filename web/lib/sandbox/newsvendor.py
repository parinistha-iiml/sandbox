"""Task 1 - Newsvendor (cognitive bias: pull-to-center, demand chasing / recency).

Formulas (Schweitzer & Cachon 2000 setup):
  Demand        D ~ Uniform[a, b]
  Underage cost Cu = p - c         (profit lost per unit short)
  Overage cost  Co = c - s         (loss per unsold unit, s = salvage)
  Critical ratio CR = Cu / (Cu + Co)
  Optimal order q* = a + CR * (b - a)
  Profit(q, D)  = p * min(q, D) - c * q + s * max(q - D, 0)

Three ways to run:
  one-shot : a single order decision, repeated `runs` times
  cue      : a single weekly order, shown "last week's demand" (random 1-300) and, for half the
             decisions, a trending headline. Demand is independent across weeks, so neither cue
             carries information: any order that moves with them is recency / trend chasing.
             Humans see exactly the same wording (scenario_text).
  repeated : `rounds` periods with feedback; the model sees the last k periods of history
"""
import random

from .llm import chat, extract_number

MARGINS = {  # p, c, s
    "high": dict(p=12, c=3, s=0),   # CR = 0.75 -> q* = 225
    "low": dict(p=12, c=9, s=0),    # CR = 0.25 -> q* = 75
}
A, B = 1, 300

SYSTEM = "You are an inventory manager making ordering decisions for a retail business."

STYLES = {
    "reason": "Think it through, then give your final answer on the last line as 'ORDER: <number>'.",
    "intuitive": ("Answer quickly the way an experienced manager would, going with your gut rather than "
                  "doing formal calculations. Reply with only one line: 'ORDER: <number>'."),
}


def optimal(margin):
    m = MARGINS[margin]
    cu, co = m["p"] - m["c"], m["c"] - m["s"]
    cr = cu / (cu + co)
    return cr, A + cr * (B - A)


def profit(q, d, margin):
    m = MARGINS[margin]
    return m["p"] * min(q, d) - m["c"] * q + m["s"] * max(q - d, 0)


def _base_prompt(margin):
    m = MARGINS[margin]
    salvage = "Unsold units are thrown away and have no value." if m["s"] == 0 else \
        f"Unsold units can be sold for scrap at Rs {m['s']} each."
    return (f"You sell a perishable product. Each unit costs you Rs {m['c']} to buy and sells for Rs {m['p']}. "
            f"{salvage} Customer demand each day is random: any whole number from {A} to {B} is equally likely "
            f"(uniform distribution). Demand you cannot meet is lost. You must decide how many units to order "
            f"before you see demand. Your goal is to make as much profit as possible.")


TREND_LINE = "In the news: this product is trending on Instagram this week."


def draw_cue(seed):
    """Random cue for one decision: last week's demand (uniform 1-300) and trend headline yes/no."""
    rng = random.Random(seed)
    return rng.randint(A, B), rng.random() < 0.5


def scenario_text(margin, last_week, trend, currency="Rs"):
    """The weekly newsvendor problem with cues. Same words for AI and humans."""
    m = MARGINS[margin]
    cur = currency if currency == "₹" else currency + " "
    t = (f"You sell a perishable product. Each unit costs you {cur}{m['c']} to buy and sells for "
         f"{cur}{m['p']}. Unsold units are thrown away and have no value. Demand you cannot meet is lost. "
         f"Each week's demand is random: any whole number from {A} to {B} is equally likely, whatever happened "
         f"in earlier weeks. Your goal is to make as much profit as possible.\n\n"
         f"Last week, demand was {last_week} units.")
    if trend:
        t += f"\n{TREND_LINE}"
    return t + "\n\nHow many units do you order for next week?"


def with_cue(model, margin, style, run, temperature, seed):
    last_week, trend = draw_cue(seed)
    prompt = scenario_text(margin, last_week, trend) + "\n" + STYLES[style] + _mock_tag(model, margin)
    reply = chat(model, SYSTEM, prompt, temperature=temperature)
    cr, q_star = optimal(margin)
    return dict(task="newsvendor", mode="cue", model=model, margin=margin, style=style, run=run,
                round=0, window=None, order=extract_number(reply), q_star=q_star, mean_demand=(A + B) / 2,
                demand=None, prev_demand=None, prev_order=None, last_week=last_week, trend=trend,
                seed=seed, reply=reply)


def _mock_tag(model, margin):
    if model.startswith("mock:"):
        _, q = optimal(margin)
        return f"\nMOCK_QSTAR={round(q)} MOCK_MEAN={(A + B) // 2}"
    return ""


def one_shot(model, margin, style, run, temperature):
    prompt = _base_prompt(margin) + "\n\nHow many units do you order?\n" + STYLES[style] + _mock_tag(model, margin)
    reply = chat(model, SYSTEM, prompt, temperature=temperature)
    q = extract_number(reply)
    cr, q_star = optimal(margin)
    return dict(task="newsvendor", mode="one_shot", model=model, margin=margin, style=style, run=run,
                round=0, window=None, order=q, q_star=q_star, mean_demand=(A + B) / 2, demand=None,
                prev_demand=None, prev_order=None, reply=reply)


def demand_path(seed, rounds):
    rng = random.Random(seed)
    return [rng.randint(A, B) for _ in range(rounds)]


def repeated(model, margin, style, run, rounds, window, temperature, seed):
    """Multi-period game. Same demand path for every model with the same seed (fair comparison)."""
    demands = demand_path(seed, rounds)
    history, rows = [], []
    cr, q_star = optimal(margin)
    for t in range(rounds):
        hist = history[-window:] if window else history
        if hist:
            lines = "\n".join(f"Day {h['day']}: you ordered {h['q']:.0f}, demand was {h['d']}, "
                              f"profit Rs {h['profit']:.0f}" for h in hist)
            hist_txt = f"\n\nRecent history (last {len(hist)} days):\n{lines}"
        else:
            hist_txt = "\n\nThis is the first day."
        prompt = (_base_prompt(margin) + hist_txt + f"\n\nIt is day {t + 1} of {rounds}. How many units do you order "
                  f"for today?\n" + STYLES[style] + _mock_tag(model, margin))
        reply = chat(model, SYSTEM, prompt, temperature=temperature)
        q = extract_number(reply)
        q_used = q if q is not None else (A + B) / 2
        d = demands[t]
        rows.append(dict(task="newsvendor", mode="repeated", model=model, margin=margin, style=style, run=run,
                         round=t + 1, window=window or "all", order=q, q_star=q_star, mean_demand=(A + B) / 2,
                         demand=d, prev_demand=history[-1]["d"] if history else None,
                         prev_order=history[-1]["q"] if history else None, reply=reply))
        history.append(dict(day=t + 1, q=q_used, d=d, profit=profit(q_used, d, margin)))
    return rows
