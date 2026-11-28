# Put the participant study on Vercel

## How the pieces fit
| Part | Where it runs | What it does |
|---|---|---|
| `web/` folder | **Vercel** (free) | Public link for people: shop task + stock task. Saves to Neon. |
| Neon database | Neon (free) | Stores every answer (humans + AI). |
| `app.py` (start_windows.bat) | **Your laptop** | Runs the AI experiments (Groq), shows Results, downloads data. |

- Participants never need your laptop to be on.
- AI runs stay on the laptop: Vercel stops any function after about 5 minutes, and a full run takes much longer.
- No API key goes to Vercel. Only `DATABASE_URL`.

## If the site shows 404 or "the build isn't working"
- Almost always: **Root Directory is not `web`**. Vercel → Project → Settings → Build and Deployment → Root Directory → `web` → Save → Deployments → ⋯ → Redeploy.
- Framework Preset: **Other**. Leave Build Command and Output Directory empty (`web/vercel.json` sets them).
- `web/public/index.html` must be on GitHub (run `python build_web.py`, then commit it).
- Build OK but answers don't save: `DATABASE_URL` is missing in Vercel, or you added it after deploying (redeploy).

## Steps (about 10 minutes)
1. **GitHub**: make a new **private** repo and upload the whole folder.
   - `.gitignore` already keeps out `api_key.env`, `results/` and `human/`. Double-check `api_key.env` is NOT on GitHub.
2. **Vercel** → Add New → Project → import the repo.
   - **Root Directory: `web`** (important).
   - Framework preset: Other. No build command.
3. **Environment variable** (Project → Settings → Environment Variables):
   - `DATABASE_URL` = your Neon connection string (same one as in `api_key.env`).
   - Or: Vercel → Storage / Integrations → Neon, which adds it for you.
4. Deploy. Open `https://<your-project>.vercel.app` on your phone and do both tasks once.
5. On the laptop app → Data tab → check the new rows appear. Delete your test rows if you like.
6. Share the link.

## If you change products or wording
```
python build_web.py
```
This rewrites `web/public/index.html`. Commit + push; Vercel redeploys on its own.

## What the site shows
- Task 1: Zipcart at 11:30 pm (one of 40 random screens).
- Task 2: **Le Petit Matin**, the 5-day croissant bakery. Each person gets a random margin (₹30 or ₹90 cost, ₹120 price) and one of 20 demand paths. Half of people (the trend group) see an Instagram #CroissantCrunch post from Day 3 on. Every day is saved as its own row (`human_bakery` table), so people who quit halfway still count.
- No AI advice in the bakery, so you can share the link before the AI runs.

## Handy links (for the video)
- `/?task=bakery`: go straight to the bakery (still saves)
- `/?task=bakery&demo=1&arm=trend&margin=high`: demo with the Instagram post, **nothing saved**
- On the laptop: `python serve_web.py`, then open http://localhost:8000 (same page; it saves to Neon if DATABASE_URL is set, otherwise demo only). The app's 🥐 Bakery tab shows a preview too.
