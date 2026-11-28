# Saving everything to a Neon database

Once connected, every shopper, every bakery day and every AI run is saved to your Neon database as it happens. Nothing is lost if the laptop restarts, and the data is safe even if the app is hosted online.

Without a database, the app works exactly as before and saves to files on this laptop.

## 1. Create the database (5 minutes, free)
1. Go to **neon.tech** → Sign up (Google sign-in is fine).
2. **Create project**. Any name, e.g. `zipcart`. For the region, pick **AWS Asia Pacific (Singapore)**, the closest to India. Keep the default Postgres version.
3. On the project dashboard, click **Connect**. Copy the **connection string**. It looks like:
   `postgresql://neondb_owner:xxxxxxxx@ep-something-pooler.ap-southeast-1.aws.neon.tech/neondb?sslmode=require`

## 2. Connect the app
1. Open `api_key.env` and paste the string after `DATABASE_URL=`. Use one line, no quotes:
   `DATABASE_URL=postgresql://neondb_owner:...@ep-...neon.tech/neondb?sslmode=require`
2. Save the file, then close and restart the app.
3. The left sidebar should say **"Database connected: …"**. The tables are created automatically the first time.

## 3. Move your earlier results in (once)
**Data** tab → **Copy local files to database**. It copies your existing AI runs and human answers. It's safe to press twice: nothing gets copied twice.
(Command line: `python run.py import-db`)

## 4. Where things are saved
| Table | One row per | Main columns |
|---|---|---|
| `human_cart` | shopper | `code` (which screen they saw, what they bought, time taken), `created_at` |
| `human_bakery` | one bakery day per row | `pid`, `margin`, `arm` (trend/control), `path_seed`, `day`, `order_qty`, `demand`, `trend_shown` |
| `human_newsvendor` | old one-off stock decision (earlier answers kept) | `margin`, `last_week`, `trend`, `initial_order`, `ai_advice`, `final_order`, `created_at` |
| `ai_results` | AI decision or shopping trip | `task`, `model`, `run_file`, `payload` (the full record, including the AI's reply) |

To look at answers as they arrive: Neon console → **SQL Editor**, then for example:
```sql
select created_at, margin, last_week, trend, initial_order, final_order
from human_newsvendor order by id desc;
```

## 5. Good to know
* **Keep the connection string private.** It contains a password. Don't show `api_key.env` on screen, and don't upload it anywhere.
* **First load can be slow.** Neon's free database sleeps when unused and takes a few seconds to wake.
* **Mock test runs** (`mock:cart`, `mock:newsvendor`) are never saved to the database.
* **The Results tab, the charts and Download results.zip all read from the database**, so everyone's answers are included, whichever laptop collected them.
* **Hosting online is safe now.** If you later host the app (e.g. Streamlit Community Cloud), put the same `DATABASE_URL` line in the host's Secrets. Answers then survive restarts.
* **Delete ALL** (Data tab → Danger zone) also empties the database, so it asks you to tick a box first.
