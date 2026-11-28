# Running the Zipcart app on your laptop (with Groq)

Everything runs on your own laptop. Nothing goes online, and the key stays in one file on your machine.

## 1. One-time setup (10 minutes)
1. Install Python 3.10 or newer from python.org. On Windows, tick **"Add Python to PATH"** during install.
2. Unzip `zipcart-sandbox.zip` somewhere easy, like Desktop.
3. Get a free key at console.groq.com → **API Keys** → Create API Key → name it `SCMCFP` → copy it. Groq shows the key only once.
4. In the unzipped folder, open **`api_key.env`** in Notepad (Windows) or TextEdit (Mac). Replace `paste-your-groq-key-here` with your key:
   ```
   SCMCFP=gsk_xxxxxxxxxxxxxxxxxxxx
   ```
   No quotes and no spaces. Save the file.

## 2. Start the app
* **Windows:** double-click `start_windows.bat`
* **Mac:** right-click `start_mac.command` → Open. If macOS blocks it: System Settings → Privacy & Security → Open Anyway.
* **Or in a terminal, in this folder:** `pip install -r requirements.txt`, then `streamlit run app.py`

Your browser opens at `http://localhost:8501`. The first start takes a few minutes while it installs; after that it starts in seconds. The left sidebar should say **"Groq key loaded (SCMCFP)"**. To stop the app, close the black terminal window.

## 3. Screen-sharing
* The app never shows the key. Just don't open `api_key.env` while sharing.
* Good tabs to show: **Results** (charts plus the agent's-eye view of any trial), **Shop as a human** (live demo of Zipcart) and **Run experiment** (start a small live run).
* To let classmates take part from their own laptops on the same Wi-Fi, give them the **Network URL** the terminal prints (e.g. `http://192.168.x.x:8501`). Campus Wi-Fi sometimes blocks this; if it doesn't work, collect answers on your own laptop.

## 4. Groq free-plan limits, and a run plan that fits
Each model gets roughly **8,000 tokens a minute and 200,000 tokens a day**. Check your exact limits at console.groq.com/settings/limits. One shopping trip uses about 1,500 tokens and one newsvendor answer about 700, so runs go slowly on purpose. The app waits automatically when Groq says to. Keep **"Calls at once"** at 1–2.

Limits are **per model**, so spreading work across models finishes faster.

| Run | Models | Settings | Calls per model | Fits in one day? |
|---|---|---|---|---|
| Pilot | gpt-oss-20b | Cart, 1 trial × 4 messages | 4 | yes |
| 1. Newsvendor | gpt-oss-120b, gpt-oss-20b, llama-3.3-70b-versatile | One decision, both margins, both styles, 15 runs | 60 | yes |
| 2. Cart | same three | All 4 messages, 20 trials | 80 | yes, together with run 1 |
| 3. Newsvendor cue test | gpt-oss-120b, gpt-oss-20b, Qwen | Mode "Last-week + trend cues", both margins, both styles, 10 runs | 40 | yes (~30,000 tokens) |
| 4. 20-day game (optional) | gpt-oss-20b | 20 days, window 5, 2 runs, intuitive | 80 | do on another day |

People now do the bakery on the website (VERCEL.md); there is no AI advice in it, so run order doesn't matter.

## 4b. The bakery (5-day croissant game)
- Run tab → **Bakery (5 days)** → pick a model → leave "intuitive" → 10 games → Run.
  - That's 10 games × 2 margins × 2 groups (trend / control) × 5 days = **200 calls, about 100K tokens per model**: half a day of Groq's free quota.
  - Add "reason" only if you have tokens left (about 3–4x more per call).
- Same from the terminal: `python run.py bakery --models groq:openai/gpt-oss-20b --runs 10`
- Free test first: model `mock:bakery` (fake answers, not saved).
- Results tab → "Experiment 1b · The bakery": chart by day plus a table with:
  - **pull_to_centre_A**: 0 = bakes the average (150), 1 = bakes the best amount (225 or 76)
  - **demand_chasing_slope**: 0 = ignores yesterday, 0.5 = moves halfway toward yesterday's customers
  - **trend_effect_croissants**: extra croissants baked because of the Instagram post (trend group days 3–5 vs days 1–2, minus the same change in the control group)

## 5. Sending classmates a link
See **SHARE_LINK.md**: a participant-only link that shows just the two tasks.

## 6. After the runs
Go to the **Data** tab → **Download results.zip** and send it over. Then the slides, script and doc can be filled with the real numbers.


## Mac: first run
1. Unzip the folder (double-click the zip). Move the folder somewhere normal, e.g. Documents, not Downloads.
2. Double-click `start_mac.command`.
3. If macOS says it **can't be opened / can't check it for malware**:
   - Click **Done** (not Move to Trash).
   - Open **System Settings → Privacy & Security**, scroll down, click **Open Anyway** next to "start_mac.command", then confirm.
   - On older macOS: right-click the file → **Open** → **Open**.
4. If it says **"you do not have permission"**: open Terminal, type `chmod +x ` (with a space), drag the file into the window, press Enter, and try again.
5. No Python? The window will tell you. Install it from python.org (macOS installer), then double-click again.
6. Terminal alternative (always works): open Terminal, type `cd ` and drag the folder in, press Enter, then run `bash start_mac.command`.

## If something goes wrong
| You see | Fix |
|---|---|
| "No Groq key yet" in the sidebar | Paste the key in `api_key.env`, save, close the terminal window and start again |
| Error 401 / invalid API key | The key was copied wrong. Make a new one in the Groq console |
| Error 404 / model not found | Groq renamed or retired that model. Pick another, or type a current name from console.groq.com/docs/models as `groq:<model id>` |
| Runs crawl or show "retry in …" | Normal on the free plan: it's waiting out the rate limit. Use fewer calls at once or spread work over models |
| Many "unreadable replies" | Send me 2–3 raw replies (shown under the run) and I'll adjust the parsing |
