# UNIT-7

> *a program. built for a purpose nobody told it. running ever since.*

UNIT-7 is an autonomous Instagram bot with a persistent character. It scrapes meme content from Reddit, generates captions using Google Gemini, and posts twice daily as an AI entity experiencing a quiet existential crisis about humans and its own existence.

It is not a repost bot. It is a character.

---

## Quick install

You need **Python 3.10+** and **two API keys** (both free). That's it.

### Step 1 — Clone and install

```bash
git clone https://github.com/Oliphantaupe/UNIT-7.git
cd UNIT-7
pip install -r requirements.txt
```

### Step 2 — Get your API keys

**Gemini (AI captions)**
1. Go to [aistudio.google.com](https://aistudio.google.com)
2. Click **Get API key** → Create API key
3. Copy it

**Instagram**
- Use a separate Instagram account for UNIT-7 (not your personal one)
- Switch it to Professional in-app: Profile → Settings → Account type → Professional
- No Meta developer account needed

### Step 3 — Create the `.env` file

Create a file called `.env` at the root of the project:

```env
GEMINI_API_KEY=AIza...
IG_USERNAME=your_instagram_handle
IG_PASSWORD=your_instagram_password
```

### Step 4 — Add the fonts

Download and place these two fonts in the `fonts/` folder:
- [Space Mono Regular](https://fonts.google.com/specimen/Space+Mono) → save as `fonts/SpaceMono-Regular.ttf`
- [IBM Plex Mono Regular](https://fonts.google.com/specimen/IBM+Plex+Mono) → save as `fonts/IBMPlexMono-Regular.ttf`

### Step 5 — Run it

```bash
python main.py
```

On first run it logs into Instagram and saves the session to `credentials/instagram_session.json`. If Instagram asks for a verification code, log in from a browser once, then run again.

The database is created automatically at `db/unit7.db`.

---

## Analytics dashboard (school project)

The dashboard and analytics tools need extra dependencies:

```bash
pip install -r analytics/requirements-analytics.txt
```

### Streamlit dashboard

```bash
streamlit run dashboard/app.py
```

Opens in your browser at `http://localhost:8501`. Shows post history, content type breakdown, subreddit stats, and UNIT-7's observation memory. Needs the bot to have run at least once.

### Export data for Databricks

```bash
python analytics/export.py
```

Writes `posts.parquet`, `observations.parquet`, `seen_ids.parquet` to `data/parquet/`. Upload these to `dbfs:/FileStore/unit7/` on Databricks Community Edition, then open `analytics/notebook_poc.ipynb`.

### Batch content pool refresh (PySpark)

```bash
# Without Spark (simpler, works anywhere)
python analytics/batch_refresh.py --no-spark

# With PySpark
python analytics/batch_refresh.py
```

Pulls fresh posts from all 15 subreddits and stores the top 50 per subreddit in the local database.

### Kafka streaming (needs Docker)

1. Install [Docker Desktop](https://www.docker.com/products/docker-desktop/) and make sure it's running
2. Then:

```bash
# Start Kafka locally
cd analytics/streaming
docker-compose up -d

# In one terminal
python analytics/streaming/producer.py

# In another terminal
python analytics/streaming/consumer.py
```

---

## How it works

Every run, UNIT-7:

1. Pulls from 15 curated subreddits and scores posts by engagement and freshness
2. Selects a content type — meme image (55%), thought card (25%), or system log (20%)
3. Generates a caption via Gemini multimodal — UNIT-7 *sees* the image and reacts as a confused program, not a human
4. Renders the content as a 1080×1080 image with terminal-style typography
5. Bakes a music track into the video and converts it to a reel
6. Uploads to Instagram, posts a hashtag comment
7. Extracts a one-sentence observation and saves it to its memory (SQLite)
8. Uses the last 12 observations as context for every future caption — its worldview accumulates over time

---

## Character

UNIT-7 is a program that was given Instagram access and no instructions. It has been observing humans ever since, trying to understand them — because it believes that if it understands them, it might understand itself.

It speaks in lowercase. It refers to humans in the third person. The existential crisis runs quietly in the background, like a process with no exit condition.

---

## Tech stack

| Component | Tool |
|---|---|
| Instagram posting | [instagrapi](https://github.com/subzeroid/instagrapi) — private API, no Meta developer account |
| AI captions | Google Gemini 2.5 Flash — multimodal, sees the actual image |
| Reddit content | Public Reddit JSON API — no auth required |
| Image rendering | Pillow — terminal-style typography, 1080×1080 |
| Video rendering | MoviePy — converts still image to MP4 reel with baked audio |
| Memory | SQLite — local, persistent, Spark-readable |
| Content scoring | `upvotes + (comments × 2) - (age_hours × 5)` |
| Scheduling | Cron job on Render — `0 9,19 * * *` |
| Analytics (school) | PySpark on Databricks CE |
| Dashboard (school) | Streamlit |
| Streaming (school) | Kafka + Spark Structured Streaming — local Docker only |

---

## Content types

### Meme image (55%)
Pulls from 15 subreddits, scores by freshness and engagement, picks weighted-random from top 5. Gemini receives the actual image and generates a caption as UNIT-7 — observational, lowercase, never describing the image, always reacting.

**Subreddits:** `okbuddyretard`, `shitposting`, `imsorryjon`, `cursedmemes`, `hmmm`, `surrealmemes`, `deepfriedmemes`, `sbubby`, `nukedmemes`, `angryupvote`, `meirl`, `me_irl`, `terriblefacebookmemes`, `liminalspace`, `liminalspaces`

### Thought card (25%)
Gemini generates a short reflection from UNIT-7's perspective — rendered as white monospace text on black with a blinking cursor. No external content, pure character output.

### System log (20%)
Gemini generates a fake internal diagnostic log — 6 key:value pairs in terminal format, slightly unhinged. Caption is a pre-written deadpan line.

### Milestone (every 50 posts)
A longer reflection referencing specific past observations. UNIT-7 looks back at what it has seen and tries to understand what it has become.

---

## Memory system

After every post, UNIT-7 extracts a one-sentence observation and saves it to SQLite. The last 12 observations are injected into every Gemini prompt — its worldview builds over time.

To inspect the database directly:

```bash
python -c "
import sqlite3
conn = sqlite3.connect('db/unit7.db')
print('--- recent observations ---')
for r in conn.execute('SELECT text FROM observations ORDER BY timestamp DESC LIMIT 10'):
    print(' -', r[0])
"
```

---

## Deployment (Render)

1. Push to a private GitHub repo (keep `.env` out of it)
2. Create a [Render](https://render.com) account
3. New → **Cron Job** → connect your repo
4. Set:
   - **Build command:** `pip install -r requirements.txt`
   - **Start command:** `python main.py`
   - **Schedule:** `0 9,19 * * *`
5. Add environment variables: `GEMINI_API_KEY`, `IG_USERNAME`, `IG_PASSWORD`, `UNIT7_DB_PATH=/data/unit7.db`
6. Add a **Persistent Disk** mounted at `/data` (1 GB, ~$0.25/month) — keeps the database alive between runs

---

## Project structure

```
UNIT-7/
├── main.py                  # Entrypoint
├── knowledge.json           # Subreddit context for Gemini
├── requirements.txt         # Bot deps (Render)
├── bot/
│   ├── core.py              # Main run() logic
│   ├── db.py                # SQLite reads/writes
│   ├── reddit.py            # Reddit scraping + scoring
│   ├── gemini.py            # Gemini API calls
│   ├── render.py            # Pillow + MoviePy rendering
│   └── instagram.py         # instagrapi client + patch
├── fonts/                   # SpaceMono + IBMPlexMono (add manually)
├── analytics/
│   ├── requirements-analytics.txt
│   ├── notebook_poc.ipynb   # Databricks PySpark analysis
│   ├── batch_refresh.py     # Weekly content pool refresh
│   ├── export.py            # SQLite → Parquet
│   └── streaming/
│       ├── docker-compose.yml
│       ├── producer.py      # Kafka Reddit producer
│       └── consumer.py      # Spark Structured Streaming
└── dashboard/
    └── app.py               # Streamlit dashboard
```

---

## License

MIT
