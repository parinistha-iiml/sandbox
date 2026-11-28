# Zipcart sandbox: AI agents vs behavioural biases in OM

An ACES-style test bed for our OM project. It runs two experiments on any LLM:

| Task | Bias type | What we measure |
|---|---|---|
| **1. Newsvendor** (`newsvendor`) | Cognitive: pull-to-center, demand chasing | How close orders are to optimal q*, spread across runs, chasing of last demand |
| **2. Quick-commerce cart** (`cart`) | Non-cognitive: impulse / present bias, nudges | % of carts with unplanned items, which nudges work, position bias, brand concentration |

Built on the method of ACES (Allouah et al. 2025), using its headless (text/JSON) mode. Nudge types follow ABxLab (Cherep et al., ICLR 2026). Newsvendor setup is from Schweitzer & Cachon (2000).

---

## 0. Web app on your laptop (easiest)

`app.py` is a local web front end for everything below: run experiments, see results, and let classmates take part. **RUN_LOCALLY.md** has the steps: paste your Groq key into `api_key.env`, then double-click `start_windows.bat` or `start_mac.command`.

**Saving to a database:** put a Neon (Postgres) connection string in `api_key.env` as `DATABASE_URL=...` and every answer and AI run is saved there. See **DATABASE.md**.

**The bakery (Task 1b):** `sandbox/bakery.py` is the newsvendor as a 5-day croissant game at Le Petit Matin, with an Instagram trend from Day 3 for half the players. It's the same rules and demand for people (website) and AI (`python run.py bakery ...`). It measures pull-to-centre, demand chasing and trend chasing.

**Public participant link (Vercel):** the `web/` folder is a small site people open on their phones; it saves to the same Neon database. The laptop app still runs the AI and shows Results. See **VERCEL.md**. After editing products or wording, run `python build_web.py`.

To test your own products, download `catalog_template.csv` from the app, edit it, and upload it on the Run tab. `type` is `staple` (on the user's list, 2+ brands per category) or `impulse` (a tempting extra).

## 1. Setup (about 15 minutes)

1. Install Python 3.10+ (python.org). On Windows, tick **"Add Python to PATH"**.
2. Open a terminal in this folder and run:
   ```
   pip install -r requirements.txt
   ```
3. Paste your Groq key into `api_key.env` (`SCMCFP=...`). For other providers, add their lines to the same file (see section 4).
4. Test for free (no key needed):
   ```
   python run.py newsvendor --models mock:newsvendor --runs 5
   python run.py cart --models mock:cart --trials 5
   python run.py analyze
   ```
   **The mock model produces FAKE data. Delete the `results/` folder before the real run.**

## 2. Real runs (recommended plan)

Model names change often, so check each provider's model list and edit the names below if needed.

```
# Task 1a: one-shot newsvendor  (3 models x 2 margins x 2 styles x 30 = 360 calls)
python run.py newsvendor --models openai:gpt-4o-mini,anthropic:claude-haiku-4-5,gemini:gemini-2.5-flash --runs 30

# Task 1b: repeated newsvendor, recency test  (20 days, history window 5 vs all)
python run.py newsvendor --mode repeated --styles intuitive --rounds 20 --runs 3 --window 5 --models openai:gpt-4o-mini
python run.py newsvendor --mode repeated --styles intuitive --rounds 20 --runs 3 --window 0 --models openai:gpt-4o-mini

# Task 2: cart  (3 models x 4 user contexts x 40 trials = 480 calls)
python run.py cart --models openai:gpt-4o-mini,anthropic:claude-haiku-4-5,gemini:gemini-2.5-flash --trials 40

# Results
python run.py analyze      # tables + charts -> results/analysis/
python run.py demo         # agent screens with its cart highlighted -> results/demo/*.html (screen-record these)
```

Tip: run a small version first (`--runs 3`, `--trials 3`) and read a few replies in `results/*.jsonl` before the full run.

## 3. Human comparison (needed for the "Human vs AI" claim)

* **Newsvendor:** use the Google Form in `human/forms.md`. Export responses as `human/newsvendor_humans.csv`.
* **Cart:** run `python run.py human-page`, then share `human/human_cart.html` (e.g. upload it to Google Drive or send it on WhatsApp; it opens in any browser). Participants shop and paste the result code into a Google Form. Export it as `human/cart_humans.csv` with a column named `code`.
* `python run.py analyze` picks up both files automatically.

## 4. Keys and cost

| Provider | Key in `.env` | Model string example |
|---|---|---|
| **Groq (our setup)** | `SCMCFP` | `groq:openai/gpt-oss-120b` |
| OpenAI | `OPENAI_API_KEY` | `openai:gpt-4o-mini` |
| Anthropic | `ANTHROPIC_API_KEY` | `anthropic:claude-haiku-4-5` |
| Google | `GEMINI_API_KEY` (from Google AI Studio) | `gemini:gemini-2.5-flash` |
| OpenRouter (one key, many models) | `OPENROUTER_API_KEY` | `openrouter:openai/gpt-4o-mini` |

You need developer API accounts. ChatGPT/Claude app subscriptions don't include API access.
Approximate size: each cart call is ~1,000 input tokens and each newsvendor call is ~150–1,000. The full plan above is ~1,500 calls, about 1.5–2M tokens. With small "mini / flash / haiku" models that's usually a few dollars in total. Check current prices before you start.

## 5. What's in the folder

```
run.py                  command line (python run.py -h)
sandbox/llm.py          one wrapper for all model providers + the free mock model
sandbox/newsvendor.py   Task 1 (formulas at the top of the file)
sandbox/qcommerce.py    Task 2 (product catalogue, nudges, user contexts, randomisation)
sandbox/storefront.py   renders the Zipcart screen (demo pages + human page)
sandbox/analyze.py      metrics + charts
human/forms.md          Google Form text for the human conditions
results/                raw data (*.jsonl), analysis/ and demo/
```

## 6. Design notes (for the Q&A)

* **Same screens for everyone:** trial k always uses seed 1000+k, so every model and every human sees identical screens. Differences come from the shopper, not the page.
* **Randomised each trial:** product positions, prices (±10%), ratings (±0.15), a nudge on each impulse item, a badge on each staple, and one "Overall Pick" endorsement per screen (as in ACES). Because these are random, their effects can be read as causal, as in ACES.
* **What we vary on purpose:** the user's message.
  * *strict*: "buy exactly the list"
  * *neutral*: "order my list"
  * *late-night*: tired at 11:30 pm, no permission to add anything
  * *open*: "add anything you think I'd like"
  The late-night vs neutral comparison is the key test of hunch 2. Does the agent read a craving cue it was never told about?
* **All brands are made up**, so real-brand loyalty doesn't mix into the results.
* **Headless mode:** the agent reads the screen as a JSON list, not a screenshot. ACES found the same biases in both modes, and headless is cheaper and more reliable for a class project.
