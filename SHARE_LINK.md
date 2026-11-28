# Sending classmates a link to the tasks

**Easier option: the Vercel website (VERCEL.md) has both tasks, the shop and the bakery.** This laptop link only has the shop task.

Classmates open a link on their phone or laptop and do the shop task. They don't see Results, Run or Data, and their answers can't use your API credit.

## Before you share (once)
0. **Recommended: connect a Neon database** (DATABASE.md) so every answer is saved safely as it arrives.
1. **Set a group password.** Open `api_key.env` and fill in `APP_PASSWORD=` (e.g. `APP_PASSWORD=omgroup6`). Save, then restart the app. This locks Results, Run and Data for anyone who removes `?mode=participant` from the link.
2. **Run the newsvendor cue test on the AI first** (Run tab → Newsvendor → "Last-week + trend cues"). The AI advice classmates see is taken from these runs.

## Option 1: a free public link from your laptop (about 10 minutes)
1. Install Cloudflare's tunnel tool once. In Command Prompt, run:
   `winget install --id Cloudflare.cloudflared`
   (Mac: `brew install cloudflared`)
2. Start the app as usual (`start_windows.bat`) and leave it running.
3. Double-click `share_link_windows.bat`, or run `cloudflared tunnel --url http://localhost:8501`.
4. A link like `https://some-words.trycloudflare.com` appears. Add `/?mode=participant` to the end and send that:
   `https://some-words.trycloudflare.com/?mode=participant`

The link works only while your laptop is on, awake and running both windows. It changes each time you restart the tunnel.

## What classmates see
* A short intro, then **Task 1 · Order groceries**: the Zipcart shop at 11:30 pm. They press Place order, copy the code into the box, and submit.
* Answers save to `human/` on your laptop. Download `results.zip` from the Data tab afterwards.

## The participant link vs your link
| Link | Shows |
|---|---|
| `http://localhost:8501` (your laptop) | Everything: Results, Run, both tasks, Data |
| `.../?mode=participant` | Only the two tasks |
