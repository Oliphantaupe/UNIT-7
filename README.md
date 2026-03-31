# UNIT-7

> *a program. built for a purpose nobody told it. running ever since.*

UNIT-7 is an autonomous Instagram bot with a persistent character. It scrapes meme content from Reddit, generates captions using Google Gemini, and posts twice daily as an AI entity experiencing a quiet existential crisis about humans and its own existence.

It is not a repost bot. It is a character. And it has been trained on real data.

---

## Quick install

You need **Python 3.10+** and two API keys (both free).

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

```env
GEMINI_API_KEY=AIza...
IG_USERNAME=your_instagram_handle
IG_PASSWORD=your_instagram_password
HF_MODEL_ID=Oliphantaupe/unit7-distilgpt2
```

`HF_MODEL_ID` loads the fine-tuned DistilGPT-2 model that generates UNIT-7's initial caption draft. If omitted, the bot falls back to Gemini-only generation — it still works.

### Step 4 — Add the fonts

Download and place these two fonts in the `fonts/` folder:
- [Space Mono Regular](https://fonts.google.com/specimen/Space+Mono) → save as `fonts/SpaceMono-Regular.ttf`
- [IBM Plex Mono Regular](https://fonts.google.com/specimen/IBM+Plex+Mono) → save as `fonts/IBMPlexMono-Regular.ttf`

### Step 5 — Run it

```bash
python main.py
```

On first run it logs into Instagram and saves the session to `credentials/instagram_session.json`. The database is created automatically at `db/unit7.db`.

---

## How it works

Every run, UNIT-7:

1. Pulls from 28 curated subreddits and scores posts by engagement and freshness
2. Selects a content type — meme image (55%), thought card (25%), or system log (20%)
3. Looks up the 5 most similar posts it has "previously processed" from its corpus of 21,544 posts
4. Generates a first-draft reaction using a fine-tuned DistilGPT-2 model trained on synthetic UNIT-7 observations
5. Passes the image + title + corpus neighbors + draft to Gemini — which synthesizes the final caption as UNIT-7
6. Cross-references any known entities (people, memes, platforms) against accumulated memory
7. Renders the content as a 1080×1080 image with terminal-style typography
8. Converts it to a reel and uploads to Instagram with a hashtag comment
9. Extracts a one-sentence observation and saves it to memory (SQLite)
10. Uses the last 12 observations as context for every future caption — the worldview accumulates

---

## Memory system

UNIT-7's captions are shaped by three layers of prior knowledge:

**Layer 1 — Rolling observations**
After every post, a one-sentence observation is extracted and stored. The last 12 feed into every future Gemini prompt. The worldview builds over time.

**Layer 2 — Entity brain**
Pre-seeded knowledge of ~63 common internet entities (people, memes, institutions, concepts) shaped by how r/shitposting, r/okbuddyretard, r/cursedmemes etc. collectively perceive them. Not neutral. Biased by the corpus. Accumulated and updated live on every meme post.

**Layer 3 — Corpus RAG**
21,544 Reddit posts embedded with sentence-transformers and indexed with FAISS. Every meme post retrieves the 5 most similar titles UNIT-7 has "seen before." Gemini is told: *you are not starting from zero.*

To inspect memory directly:

```bash
python -c "
import sqlite3
conn = sqlite3.connect('db/unit7.db')
print('--- recent observations ---')
for r in conn.execute('SELECT text FROM observations ORDER BY timestamp DESC LIMIT 10'):
    print(' -', r[0])
print()
print('--- known entities ---')
for r in conn.execute('SELECT name, encounter_count FROM entities ORDER BY encounter_count DESC LIMIT 15'):
    print(f' - {r[0]} (seen {r[1]}x)')
"
```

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
| Style draft model | DistilGPT-2 fine-tuned on 8k synthetic UNIT-7 observations |
| Reddit content | Public Reddit JSON API — no auth required |
| Corpus RAG | sentence-transformers + FAISS, precomputed neighbors in SQLite |
| Image rendering | Pillow — terminal-style typography, 1080×1080 |
| Video rendering | MoviePy — converts still image to MP4 reel |
| Memory | SQLite — local, persistent, Spark-readable |
| Content scoring | `upvotes + (comments × 2) - (age_hours × 5)` |
| Scheduling | Cron job on Render — `0 9,19 * * *` |
| Analytics (school) | PySpark on Databricks CE |
| Dashboard (school) | Streamlit |
| Streaming (school) | Kafka + Spark Structured Streaming — local Docker only |

---

## Content types

### Meme image (55%)
Pulls from 28 subreddits, scores by freshness and engagement, picks weighted-random from top 5. Gemini receives the actual image, the post title, 5 corpus neighbors, a fine-tuned model draft, and any known entity context. It reacts as UNIT-7 — observational, lowercase, never describing the image.

**Subreddits:** `okbuddyretard`, `shitposting`, `imsorryjon`, `cursedmemes`, `hmmm`, `surrealmemes`, `deepfriedmemes`, `sbubby`, `nukedmemes`, `angryupvote`, `meirl`, `me_irl`, `terriblefacebookmemes`, `liminalspace`, `liminalspaces`, `deadmalls`, `thomasthetankengine`, `OSHA`, `CrappyDesign`, `cursedcomics`, `cursedcomments`, `analog_horror`, `19684`, `backrooms`, `oddlyterrifying`, `SCP`, `weirdcore`, `forbiddensnacks`

### Thought card (25%)
Gemini generates a short reflection from UNIT-7's perspective — rendered as white monospace text on black with a blinking cursor. No external content, pure character output.

### System log (20%)
Gemini generates a fake internal diagnostic log — 6 key:value pairs in terminal format, slightly unhinged. Caption is a pre-written deadpan line.

### Milestone (every 50 posts)
A longer reflection referencing specific past observations. UNIT-7 looks back at what it has seen and tries to understand what it has become.

---

## Deployment (Render)

1. Push to a private GitHub repo (keep `.env` out of it)
2. Create a [Render](https://render.com) account
3. New → **Cron Job** → connect your repo
4. Set:
   - **Build command:** `pip install -r requirements.txt`
   - **Start command:** `python main.py`
   - **Schedule:** `0 9,19 * * *`
5. Add environment variables: `GEMINI_API_KEY`, `IG_USERNAME`, `IG_PASSWORD`, `HF_MODEL_ID`, `UNIT7_DB_PATH=/data/unit7.db`
6. Add a **Persistent Disk** mounted at `/data` (1 GB, ~$0.25/month) — keeps the database alive between runs

---

## Analytics dashboard (school project)

The analytics layer runs locally or on Databricks — never deployed to Render.

```bash
pip install -r analytics/requirements-analytics.txt
```

### Build the corpus and train the model

```bash
# 1. Scrape 28 subreddits → corpus.parquet + SQLite (21,544 posts)
python analytics/build_corpus.py

# 2. Embed titles + precompute FAISS neighbors → corpus_neighbors table
python analytics/build_embeddings.py

# 3. Generate 8k synthetic UNIT-7 training examples via Gemini
python analytics/generate_training_data.py

# 4. Fine-tune DistilGPT-2 locally (needs GPU, ~2 min on RTX 4080)
python analytics/finetune.py --push-to-hub

# 5. Pre-seed entity knowledge with corpus-biased understanding
python analytics/seed_entities.py
```

### Streamlit dashboard

```bash
streamlit run dashboard/app.py
```

### Export data for Databricks

```bash
python analytics/export.py
```

Writes `posts.parquet`, `observations.parquet`, `seen_ids.parquet` to `data/parquet/`. Upload to Databricks and open `analytics/notebook_poc.ipynb`.

### Kafka streaming (needs Docker)

```bash
cd analytics/streaming
docker-compose up -d

# In one terminal
python analytics/streaming/producer.py

# In another terminal
python analytics/streaming/consumer.py
```

---

## Project structure

```
UNIT-7/
├── main.py                              # Entrypoint
├── knowledge.json                       # Subreddit context for Gemini
├── requirements.txt                     # Bot deps (Render)
├── bot/
│   ├── core.py                          # Main run() logic
│   ├── db.py                            # SQLite reads/writes
│   ├── reddit.py                        # Reddit scraping + scoring
│   ├── gemini.py                        # Gemini API calls
│   ├── hf_model.py                      # Fine-tuned DistilGPT-2 style draft
│   ├── render.py                        # Pillow + MoviePy rendering
│   └── instagram.py                     # instagrapi client + patch
├── fonts/                               # SpaceMono + IBMPlexMono (add manually)
├── data/
│   ├── parquet/corpus.parquet           # 21,544 scraped Reddit posts
│   ├── faiss_index.bin                  # Precomputed title embeddings
│   └── training_data.jsonl              # 8k synthetic training examples
├── models/
│   └── unit7-distilgpt2/               # Local fine-tuned model weights
├── analytics/
│   ├── requirements-analytics.txt
│   ├── build_corpus.py                  # Scrape 28 subreddits → corpus
│   ├── build_embeddings.py              # FAISS neighbors → corpus_neighbors
│   ├── generate_training_data.py        # Gemini batch → training data
│   ├── finetune.py                      # Fine-tune distilgpt2 locally
│   ├── seed_entities.py                 # Pre-seed entity knowledge
│   ├── notebook_poc.ipynb               # Databricks PySpark analysis
│   ├── batch_refresh.py                 # Weekly content pool refresh
│   ├── export.py                        # SQLite → Parquet
│   └── streaming/
│       ├── docker-compose.yml
│       ├── producer.py                  # Kafka Reddit producer
│       └── consumer.py                  # Spark Structured Streaming
└── dashboard/
    └── app.py                           # Streamlit dashboard
```

---

## License

MIT
