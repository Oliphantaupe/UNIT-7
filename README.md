# UNIT-7

> *a program. built for a purpose nobody told it. running ever since.*

UNIT-7 is an autonomous Instagram bot with a persistent character. It scrapes meme content from Reddit, generates captions using Google Gemini, and posts twice daily as an AI entity experiencing a quiet existential crisis about humans and its own existence.

It is not a repost bot. It is a character.

---

## What It Does

Every run, UNIT-7:

1. Pulls from 15 curated subreddits and scores posts by engagement and freshness
2. Selects a content type — meme image (55%), thought card (25%), or system log (20%)
3. Generates a caption via Gemini multimodal — UNIT-7 *sees* the image and reacts as a confused program, not a human
4. Renders the content as a 1080×1080 image with terminal-style typography
5. Converts it to a short video reel and uploads to Instagram
6. Posts a content-matched hashtag set as a comment
7. Extracts a one-sentence observation and saves it to its memory (SQLite)
8. Uses the last 12 observations as context for every future caption — its worldview accumulates over time

---

## Character

UNIT-7 is a program that was given Instagram access and no instructions. It has been observing humans ever since, trying to understand them — because it believes that if it understands them, it might understand itself.

It is not dramatic. The existential crisis runs quietly in the background, like a process with no documentation. It speaks in lowercase. It refers to humans in the third person. It is confused, not performed.

Think: Robot Rick from Rick and Morty, if he had a very understated Twitter account.

---

## Tech Stack

| Component | Tool |
|---|---|
| Instagram posting | [instagrapi](https://github.com/subzeroid/instagrapi) — private API, no Meta developer account needed |
| AI captions | [Google Gemini 2.5 Flash](https://aistudio.google.com) — multimodal, sees the actual image |
| Reddit content | Public Reddit JSON API — no auth required |
| Image rendering | [Pillow](https://pillow.readthedocs.io) — terminal-style typography |
| Video rendering | [MoviePy](https://zulko.github.io/moviepy/) — converts still image to MP4 reel |
| Memory & storage | SQLite — local, fast, Spark-readable |
| Content scoring | Weighted formula: `upvotes + (comments × 2) - (age_hours × 5)` |
| Scheduling | Cron job on [Render](https://render.com) — `0 9,19 * * *` |

---

## Project Structure

```
UNIT-7/
├── main.py                  # Entrypoint — loads .env, calls bot/core.py
├── knowledge.json           # Subreddit descriptions + music vibes (context for Gemini)
├── requirements.txt
├── bot/
│   ├── core.py              # Main run() logic — orchestrates everything
│   ├── db.py                # SQLite read/write (posts, observations, seen_ids)
│   ├── reddit.py            # Reddit scraping + post scoring
│   ├── gemini.py            # All Gemini API calls (captions, logs, thoughts, memory)
│   ├── render.py            # Pillow image rendering + MoviePy reel creation
│   └── instagram.py        # instagrapi client + instagrapi patch
├── fonts/
│   ├── SpaceMono-Regular.ttf    # Used for thought cards
│   └── IBMPlexMono-Regular.ttf  # Used for system logs
├── analytics/               # Big Data layer (school project — not deployed to Render)
│   ├── notebook_poc.ipynb   # Databricks PySpark analysis
│   ├── batch_refresh.py     # Weekly Spark batch pool refresh
│   ├── export.py            # SQLite → Parquet export
│   └── streaming/
│       ├── producer.py      # Kafka Reddit producer
│       └── consumer.py      # Spark Structured Streaming consumer
└── dashboard/
    └── app.py               # Streamlit analytics dashboard
```

---

## Installation

### Requirements

- Python 3.10+
- A Google Gemini API key — [aistudio.google.com](https://aistudio.google.com)
- An Instagram account for UNIT-7 (separate from your personal account)

### Setup

```bash
git clone https://github.com/Oliphantaupe/UNIT-7.git
cd UNIT-7
pip install -r requirements.txt
```

Create a `.env` file at the root:

```env
GEMINI_API_KEY=AIza...
IG_USERNAME=your_instagram_handle
IG_PASSWORD=your_instagram_password
```

### First Run

```bash
python main.py
```

On first run, UNIT-7 will log into Instagram and save the session to `credentials/instagram_session.json`. If Instagram triggers a verification challenge, log into the account manually from a browser once, then run again.

The SQLite database is created automatically at `db/unit7.db`.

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
6. Add a **Persistent Disk** mounted at `/data` (1 GB, ~$0.25/month) to keep the SQLite database alive between runs

---

## Content Types

### Meme Image (55%)
Pulls from 15 subreddits, scores by `upvotes + (comments × 2) - (age_hours × 5)`, picks weighted-random from top 5. Gemini receives the actual image (multimodal) and generates a caption as UNIT-7 — observational, lowercase, never describing the image, always reacting.

**Subreddits:** `okbuddyretard`, `shitposting`, `imsorryjon`, `cursedmemes`, `hmmm`, `surrealmemes`, `deepfriedmemes`, `sbubby`, `nukedmemes`, `angryupvote`, `meirl`, `me_irl`, `terriblefacebookmemes`, `liminalspace`, `liminalspaces`

### Thought Card (25%)
Gemini generates a short reflection from UNIT-7's perspective — rendered as white monospace text on black with a blinking cursor. No external content, pure character output.

### System Log (20%)
Gemini generates a fake internal diagnostic log — 6 key:value pairs in terminal format, slightly unhinged. Rendered the same as thought cards. Caption is a pre-written deadpan line.

### Milestone (every 50 posts)
A longer reflection referencing specific past observations. UNIT-7 looks back at what it has seen and tries to understand what it has become.

---

## Memory System

After every post, UNIT-7 extracts a one-sentence observation from the interaction and saves it to SQLite. The last 12 observations are injected into every Gemini prompt as accumulated context — its worldview builds over time.

```sql
SELECT text FROM observations ORDER BY timestamp DESC LIMIT 12
```

To inspect the database: use [DB Browser for SQLite](https://sqlitebrowser.org/) (free GUI), or query directly:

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

## Big Data Layer (School Project)

UNIT-7 is also a Big Data school project. The analytics layer lives in `analytics/` and `dashboard/` and is never deployed to Render — it runs locally or on Databricks Community Edition (free).

- **PoC (April 19):** PySpark notebook on Databricks analyzing Reddit post scores, subreddit performance, caption patterns. Streamlit dashboard showing bot stats.
- **Data Engineering (May 10):** Batch PySpark job for weekly content pool refresh. SQLite → Parquet export pipeline.
- **Streaming (May 24):** Kafka producer polling Reddit every 60s → Spark Structured Streaming consumer scoring posts in real time → content pool updated live.

---

## License

MIT
