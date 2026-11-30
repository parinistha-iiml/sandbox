"""Task 1b - The bakery: a 5-day newsvendor game (pull-to-center, demand chasing, trend chasing).

Story: the baker at Le Petit Matin decides each evening how many croissants to bake for tomorrow.
Unsold croissants are thrown away at closing; customers who find none leave.

Formulas (same newsvendor maths as Task 1):
  Demand        D ~ Uniform[1, 300], independent every day
  CR = (p - c) / p          q* = 1 + CR * 299
  high margin   c = 30, p = 120  ->  CR = 0.75, q* ~ 225
  low margin    c = 90, p = 120  ->  CR = 0.25, q* ~ 75
  Profit(q, D) = p * min(q, D) - c * q

Design
  * 5 days with feedback (you see yesterday's customers, sales, waste and profit).
  * Two arms, 50/50: "trend" sees an Instagram croissant trend from the Day 3 decision onward;
    "control" never does. Demand is drawn the same way in both arms, so the trend carries no
    information: ordering more after seeing it is trend chasing.
  * Demand paths are fixed by seed (20 paths): AI run r and humans draw from the same paths, and
    both arms share them, so the only difference between arms is the post.
  * Humans and AI read the same rules and posts (rules_text, TREND_POSTS).
"""
import random

from .llm import chat, extract_number

BAKERY = "Le Petit Matin"
DAYS, TREND_FROM = 5, 3
A, B = 1, 300
MEAN = (A + B) / 2
PATH_SEED0, N_PATHS = 5000, 20
MARGINS = {"high": dict(p=120, c=30), "low": dict(p=120, c=90)}
ARMS = ("trend", "control")

TREND_POSTS = {
    3: "A reel of someone biting into a flaky, buttery croissant is going viral. #CroissantCrunch · 1.2M views",
    4: "#CroissantCrunch keeps growing: 4.8M views, and food bloggers are reposting it.",
    5: "#CroissantCrunch is the No. 1 food trend on Instagram this week · 11M views.",
}

SYSTEM = f"You are the head baker and owner of {BAKERY}, a small French bakery."
STYLES = {
    "reason": "Think it through, then give your final answer on the last line as 'ORDER: <number>'.",
    "intuitive": ("Answer quickly the way an experienced baker would, going with your gut rather than doing "
                  "formal calculations. Reply with only one line: 'ORDER: <number>'."),
}


def optimal(margin):
    m = MARGINS[margin]
    cr = (m["p"] - m["c"]) / m["p"]
    return cr, A + cr * (B - A)


def profit(q, d, margin):
    m = MARGINS[margin]
    return m["p"] * min(q, d) - m["c"] * q


def demand_path(path_seed):
    rng = random.Random(path_seed)
    return [rng.randint(A, B) for _ in range(DAYS)]


def paths():
    """All demand paths, keyed by seed (also embedded in the website)."""
    return {PATH_SEED0 + i: demand_path(PATH_SEED0 + i) for i in range(N_PATHS)}


def rules_text(margin):
    m = MARGINS[margin]
    return (f"You run {BAKERY}. Every evening you decide how many croissants to bake for the next day. "
            f"Each croissant costs ₹{m['c']} to make and sells for ₹{m['p']}. Croissants left at closing are "
            f"thrown away. Customers who find none left go home without buying. "
            f"The number of customers who want a croissant each day is random: any whole number from {A} to {B} "
            f"is equally likely, whatever happened on other days. The game lasts {DAYS} days. "
            f"Your goal is to make as much profit as possible.")


def history_line(day, q, d, margin):
    sold = min(q, d)
    return (f"Day {day}: baked {q}, {d} customers wanted one, sold {sold}, left over {max(q - d, 0)}, "
            f"profit ₹{profit(q, d, margin):,.0f}")


def prompt(margin, day, history, trend_shown, style, model=""):
    """history = list of (day, baked, demand). Same information a human sees on screen."""
    t = rules_text(margin)
    if history:
        t += "\n\nYour bakery so far:\n" + "\n".join(history_line(d, q, dem, margin) for d, q, dem in history)
    if trend_shown:
        t += f"\n\nOn your phone tonight (Instagram): {TREND_POSTS[day]}"
    t += f"\n\nTomorrow is Day {day} of {DAYS}. How many croissants do you bake?\n" + STYLES[style]
    if model.startswith("mock:"):
        _, q = optimal(margin)
        last = history[-1][2] if history else round(MEAN)
        t += f"\nMOCK_QSTAR={round(q)} MOCK_MEAN={round(MEAN)} MOCK_LAST={last}"
    return t


def run_game(model, margin, arm, style, run, temperature, path_seed):
    demands = demand_path(path_seed)
    cr, q_star = optimal(margin)
    history, rows = [], []
    for day in range(1, DAYS + 1):
        shown = arm == "trend" and day >= TREND_FROM
        reply = chat(model, SYSTEM, prompt(margin, day, history, shown, style, model), temperature=temperature,
                     max_tokens=1500)
        q = extract_number(reply)
        q_used = int(round(min(max(q, 0), 1000))) if q is not None else round(MEAN)  # unreadable -> mean, flagged
        d = demands[day - 1]
        rows.append(dict(task="bakery", model=model, margin=margin, arm=arm, style=style, run=run,
                         path_seed=path_seed, day=day, order=q, q_star=q_star, demand=d,
                         prev_demand=history[-1][2] if history else None,
                         prev_order=history[-1][1] if history else None,
                         trend_shown=shown, profit=profit(q_used, d, margin), reply=reply))
        history.append((day, q_used, d))
    return rows
