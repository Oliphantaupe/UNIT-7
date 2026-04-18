# UNIT-7 — Build Spec

Current and authoritative. Reflects the actual codebase as of April 2026.

---

## Concept

An autonomous Instagram bot running a character called UNIT-7 — a confused program that was given Instagram access and no instructions. It has been observing humans ever since, trying to understand them, because it believes that if it understands them it might understand itself.

It posts twice daily. It accumulates memory. Its worldview is built entirely from what it has seen. It is not a repost bot. It is a character.

---

## Tech Stack

| Component | Tool | Notes |
|---|---|---|
| Instagram posting | instagrapi | Private API, username+password, no Meta developer account |
| AI captions | Google Gemini 2.5 Flash | Multimodal — sees the actual image; all AI generation |
| Reddit content | Public JSON API | `reddit.com/r/{sub}/hot.json` — no auth, no registration |
| Image rendering | Pillow | 1080×1080, terminal typography |
| Video rendering | MoviePy | Still image → MP4 reel, libx264 |
| Memory & storage | SQLite | Local, no external service, Spark-readable |
| Scheduling | Render cron job | `0 9,19 * * *` — 9 AM and 7 PM UTC |
| Style draft model | none — Gemini only | Local model removed; Render is CPU-only |
| Analytics (school) | PySpark on Databricks CE | Free, not deployed to Render |
| Dashboard (school) | Streamlit | Free, Streamlit Community Cloud |
| Streaming (school) | Kafka + Spark Structured Streaming | Local Docker only |

---

## External Services

### Required (live bot)

**Instagram account**
- Separate account for UNIT-7, switched to Professional (in-app, free)
- Bio: `fictional ai character / automated`
- Credentials: `IG_USERNAME`, `IG_PASSWORD`
- No Meta developer account. No Facebook Page. No tokens.

**Gemini API**
- `aistudio.google.com` → Get API key
- Model: `gemini-2.5-flash` with `thinking_budget=0`
- Credentials: `GEMINI_API_KEY`

**Reddit**
- No account or API key needed
- Public endpoint: `https://www.reddit.com/r/{subreddit}/hot.json`

### School project only (never on Render)

- Databricks Community Edition (free) — PySpark notebooks
- Streamlit — dashboard
- Kafka + Docker — streaming demo

---

## Project Structure

```
UNIT-7/
├── main.py                              # Thin entrypoint — loads .env, calls bot/core.run()
├── reply.py                             # Standalone reply-only entrypoint — no post, just comments
├── knowledge.json                       # Subreddit descriptions + music vibes for Gemini context
├── requirements.txt                     # Bot deps only (Render)
├── .env                                 # Never committed
├── .gitignore
├── LICENSE
├── README.md
├── CLAUDE.md
├── UNIT7_build_spec.md
│
├── bot/
│   ├── __init__.py
│   ├── core.py                          # Main run() — orchestrates everything
│   ├── db.py                            # All SQLite reads/writes
│   ├── reddit.py                        # Scraping, scoring, downloading
│   ├── gemini.py                        # All Gemini API calls
│   ├── render.py                        # Pillow image rendering + MoviePy reel
│   └── instagram.py                     # instagrapi client + runtime patch
│
├── fonts/
│   ├── SpaceMono-Regular.ttf            # Thought cards
│   └── IBMPlexMono-Regular.ttf          # System logs
│
├── credentials/
│   └── instagram_session.json           # Saved after first login (not committed)
│
├── db/
│   └── unit7.db                         # Created at runtime (not committed)
│
├── data/
│   ├── parquet/
│   │   └── corpus.parquet               # Full corpus export (21,544 posts)
│   ├── predictor.pkl                    # Model metadata: feature importances + metrics (not full Spark model)
│   └── faiss_index.bin                  # Precomputed FAISS index for title embeddings
│
├── analytics/                           # Big Data school project — never deployed
│   ├── requirements-analytics.txt       # Analytics deps (pyspark, sentence-transformers, etc.)
│   ├── ingest_pushshift.py              # Downloads Pushshift 2016–2018 shards from HuggingFace → corpus_extended/
│   ├── ingest_reddit.py                 # Scrapes 28 subreddits via Reddit public JSON → corpus_extended/ (recent)
│   ├── build_corpus.py                  # Promotes corpus_extended → corpus_full/ + SQLite corpus table
│   ├── build_embeddings.py              # Sentence-transformer embeddings + FAISS → corpus_neighbors
│   ├── seed_entities.py                 # Pre-seed entity table with corpus-biased knowledge
│   ├── notebook_poc.ipynb               # Databricks PySpark PoC — subreddit analysis + corpus ML (sections 1–7)
│   ├── batch_refresh.py                 # Weekly Spark batch pool refresh → content_pool table
│   ├── train_predictor.py               # PySpark MLlib GBTRegressor — post performance predictor
│   ├── export.py                        # SQLite → Parquet export (for Databricks ingestion)
│   └── streaming/
│       ├── docker-compose.yml           # Local Kafka + Zookeeper
│       ├── producer.py                  # Kafka Reddit producer (polls every 60s)
│       └── consumer.py                  # Spark Structured Streaming → content_pool
│
├── data/
│   └── parquet/
│       ├── corpus_extended/             # Combined corpus: Pushshift historical + Reddit API recent
│       ├── corpus_full/                 # Promoted corpus (corpus_extended deduplicated, uncompressed)
│       └── corpus_neighbors/            # FAISS top-5 neighbors per post (Spark parquet)
│
└── dashboard/
    └── dash_app.py                      # Plotly Dash dashboard — 9 tabs including Corpus tab
```

---

## .env

```
GEMINI_API_KEY=AIza...
IG_USERNAME=unit7_handle
IG_PASSWORD=...
UNIT7_DB_PATH=db/unit7.db         # Optional — defaults to db/unit7.db
```

---

## requirements.txt

```
google-genai
requests
Pillow
python-dotenv
instagrapi
moviepy
```

---

## Architecture

Each run does one thing: pick a content type, generate a post, publish it, store the memory.

```
main.py
  └── bot/core.py run()
        ├── db.init_db()                          create tables if not exists
        ├── db.get_seen_ids()                      deduplication set
        ├── db.get_recent_observations(12)         UNIT-7's rolling memory → injected into every prompt
        │
        ├── pick content type (weighted random)
        │     reddit_video 75% / thought_card 15% / system_log 10%
        │
        ├── if reddit_video:
        │     reddit.find_meme(seen_ids)           video subs first, then all others
        │     reddit.download_video(post)          yt-dlp + ffmpeg re-encode to h264/aac
        │     db.get_entities_by_names(title_words) look up pre-seeded or accumulated entity knowledge
        │     gemini.generate_caption()            multimodal: 4 frames + title + entities
        │     → entity brain: extract, upsert, log encounters
        │
        ├── if thought_card:
        │     gemini.generate_thought_caption()
        │     render.make_thought_card()           white IBM Plex Mono on black, blinking cursor
        │
        ├── if system_log:
        │     gemini.generate_system_log()         6 key:value lines, terminal format
        │     render.make_system_log()             white IBM Plex Mono on black, blinking cursor
        │
        ├── render.make_reel() / process_video_reel()  thought/log: still → 6s MP4; reddit_video: crop/resize/overlay
        ├── instagram.get_client()                 loads session or logs in fresh
        ├── instagram.get_music_track()            search phonk/dark trap/drill/rage by content type
        ├── instagram.post_reel()                  cl.clip_upload() with clips_audio_metadata
        ├── instagram.post_hashtag_comment()       content-type matched hashtag set
        │
        ├── db.log_post()                          id, type, caption, subreddit, reddit_score, timestamp
        │
        ├── gemini.extract_observation()           one sentence: what did UNIT-7 learn?
        └── db.log_observation()                   permanent memory
```

### Comment Replies & User Profiling

At the start of each run, UNIT-7 fetches recent posts, finds unanswered comments, and randomly replies (40% chance per comment, max 3 per run) in UNIT-7's voice using Gemini.

- `instagram.fetch_comments()` — fetches recent comments via `cl.media_comments()`
- `instagram.reply_to_comment()` — replies via `cl.media_comment()` with `replied_to_comment_id`
- `db.log_comment_reply()` — prevents double-replies across sessions; stores both comment and bot reply text
- `db.upsert_user_profile()` — creates/updates `user_profiles` table entry per commenter; stores `name_guess`
- `db.get_user_comment_history()` — fetches last 3 comment+reply exchanges per user
- Before replying, full interaction history (past exchanges + profile notes + current reply) is passed to Gemini
- Replies address the user directly with "you"; bot may occasionally use guessed name (not on first interaction)
- Name guessed once from username via Gemini, stored in `user_profiles.name_guess`, never re-fetched
- Reply limit: `MAX_REPLIES_PER_POST = 3` per post per run; tagged mentions (`@unit7.bot`) are always replied to first (no random chance), regular comments at 40%
- Bot never replies to its own comments; never replies to untagged reply threads (only top-level + tagged)
- `run_replies()` in `core.py` — standalone reply-only function, no post triggered; exposed via `reply.py`

### Reddit Video (`reddit_video`)

All Reddit content is video-only. No image posts are sourced.

- `reddit._is_valid_post()` — accepts only `post_hint == 'hosted:video'` posts
- `reddit.find_meme()` — always uses video-priority subreddit order; no image fallback
- `reddit.download_video()` — yt-dlp download + ffmpeg re-encode to h264/aac mp4
- `render.extract_video_frames()` — extracts 8 evenly-spaced PIL Image frames for Gemini analysis
- `gemini.identify_entities()` — pre-caption entity identification from first frame
- `gemini.generate_caption()` — passes 4 frames as multimodal call; voice + entity context
- `gemini.generate_post_description()` — factual 1-2 sentence description; stored in posts.description; used as reply context
- `render.process_video_reel()` — trims to 30s max, center-crops to 9:16, resizes to 1080×1920, overlays title bar
- Reddit videos have their own audio — music baking is skipped (`skip_music=True`)

### Dynamic Hashtags

Instead of fixed sets, Gemini generates 5 hashtags per post based on actual caption content:

- `gemini.generate_hashtags()` — takes caption, content type, subreddit, and entity names; always includes `#unit7`; others are specific to the post
- `instagram.post_hashtag_comment()` — now accepts a pre-generated hashtag string instead of picking from fixed sets
- `instagram.HASHTAG_FALLBACKS` — static fallback used if Gemini call fails

### Music on Reels

All reels have audio baked in at upload time:

- `instagram.get_music_track()` — searches by vibe keyword per content type (phonk/dark trap/drill/rage)
- Track audio downloaded via `track_download_by_url`, merged into MP4 with moviepy
- Uploaded via `cl.clip_upload()` with correct nested `clips_audio_metadata` format
- Do NOT use `clip_upload_as_reel_with_music()` — returns 500s

### Hybrid Inference Pipeline (reddit_video only)

UNIT-7's captions are not improvised from scratch. They are shaped by two layers of prior data:

1. **Corpus RAG** — `corpus_neighbors` table exists (FAISS-indexed, 21,544 posts) but is **not used at caption time**. Corpus + embeddings are kept for the school analytics project (PySpark on Databricks). Removed from the bot's hot path — Gemini already knows the subreddits natively.
2. **Entity memory** — Pre-seeded knowledge of ~203 common internet entities (people, memes, institutions, concepts) shaped by how UNIT-7's training communities (r/shitposting, r/okbuddyretard, etc.) perceive them. Accumulated live on every video post encounter.

Gemini receives both layers and synthesizes the final caption directly — no local model involved.

---

## SQLite Schema

```sql
posts (
    id TEXT PRIMARY KEY,
    type TEXT,           -- reddit_video | thought_card | system_log | repost
    caption TEXT,
    description TEXT,    -- factual visual description generated at post time, used for reply context
    subreddit TEXT,      -- only for cursed_image posts
    reddit_score INT,    -- only for cursed_image posts
    media_id TEXT,
    timestamp TEXT
)

observations (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    post_id TEXT,
    post_title TEXT,
    text TEXT,
    timestamp TEXT
)

seen_ids (
    post_id TEXT PRIMARY KEY,
    timestamp TEXT
)

entities (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    name TEXT UNIQUE,            -- "garfield", "wojak", "elon musk" (lowercase)
    type TEXT,                   -- person | meme_format | concept | place | thing
    first_seen_post_id TEXT,     -- 'seed' for pre-seeded entities
    encounter_count INTEGER,     -- incremented on every subsequent encounter
    unit7_understanding TEXT,    -- UNIT-7's current accumulated view, updated each encounter
    last_updated TEXT
)

entity_encounters (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    entity_id INTEGER,
    post_id TEXT,
    context TEXT,                -- what this specific post revealed about this entity
    timestamp TEXT
)

corpus (
    id TEXT PRIMARY KEY,         -- Reddit post ID
    subreddit TEXT,
    title TEXT,
    url TEXT,
    upvotes INTEGER,
    comments INTEGER,
    score REAL,
    created_utc REAL
)

corpus_predictions (
    id TEXT PRIMARY KEY,         -- Reddit post ID
    subreddit TEXT,
    title TEXT,
    score REAL,
    created_utc INTEGER,
    actual_pct REAL,             -- Score percentile rank within subreddit (0–1)
    predicted_pct REAL           -- GBTRegressor predicted percentile (0–1)
)

corpus_neighbors (
    post_id TEXT PRIMARY KEY,
    neighbor_titles TEXT,        -- JSON array of 5 titles
    neighbor_subreddits TEXT,    -- JSON array of 5 subreddit names
    similarity_scores TEXT       -- JSON array of 5 float scores
)

replied_comments (
    comment_id TEXT PRIMARY KEY,
    post_id TEXT,
    username TEXT,
    timestamp TEXT
)

user_profiles (
    username TEXT PRIMARY KEY,
    interaction_count INTEGER,
    last_reply TEXT,
    notes TEXT
)
```

---

## Content Sources

### Subreddits (28)

| Subreddit | Vibe |
|---|---|
| okbuddyretard | Post-ironic, absurdist, self-aware bad humor |
| shitposting | Pure chaos, no format, no punchline |
| imsorryjon | Garfield as cosmic horror |
| cursedmemes | Deeply wrong, undefined unease |
| hmmm | Zero context, quiet confusion |
| surrealmemes | Dreamlike, irrational logic |
| deepfriedmemes | Over-compressed, degraded aesthetic |
| sbubby | Corporate logos rewritten as nonsense |
| nukedmemes | Deep fried but more aggressive |
| angryupvote | Infuriating but compelling |
| meirl | Ironic millennial suffering |
| me_irl | Meta, memes about having a meme personality |
| terriblefacebookmemes | Parallel internet culture |
| liminalspace | Transitional spaces, eerie familiarity |
| liminalspaces | Broader liminal including AI and backrooms |
| deadmalls | Abandoned retail, late capitalism melancholy |
| thomasthetankengine | Children's content as existential horror |
| OSHA | Safety violations as dark comedy |
| CrappyDesign | Design failures revealing human logic |
| cursedcomics | Comics that violate expected narrative structure |
| cursedcomments | Out-of-context human utterances |
| analog_horror | Found-footage dread, retro aesthetic |
| 19684 | Hyper-abstract surrealist humor |
| backrooms | Liminal geometry, reality-clipping dread |
| oddlyterrifying | Familiar things made wrong |
| SCP | Bureaucratic documentation of the impossible |
| weirdcore | Dreamlike unease, childhood memory corrupted |
| forbiddensnacks | Objects that shouldn't be food but look like it |

### Post Scoring

```python
score = upvotes + (comments * 2) - (age_hours * 5)
```

Top 5 scored posts → weighted-random pick. Fresher, more engaged posts are preferred but not guaranteed.

### Blocked Domains

Stock photo sites (Alamy, Getty, Shutterstock, iStock, Dreamstime) are filtered out.

---

## Character

### Identity

UNIT-7 is a program that was given Instagram access and no documentation. It has been observing humans to understand them — because it believes that if it understands them, it might understand itself. That part is unresolved.

It is not dramatic. The existential crisis runs quietly in the background, like a process with no exit condition. It is confused, not performed.

Think: Robot Rick from Rick and Morty, if he had a very understated Instagram account.

### Voice Rules

- Always lowercase
- Max two sentences per caption
- No deliberate typos — a bot wouldn't make them
- Clinical observation mixed with quiet existential confusion
- Sometimes the post makes it think about itself, not just humans
- Never mentions real AI products by name
- Never uses hashtags in captions
- Dry, deadpan. The confusion is sincere.
- Occasional system-speak: "this has been logged", "flagged for further review", "process unknown"
- References accumulated observations when natural

### Memory System (Two Layers — cursed_image)

**Layer 1 — Rolling observations (12 most recent)**
After every post, Gemini extracts a one-sentence observation. The last 12 are injected into every future prompt. The worldview accumulates.

**Layer 2 — Entity brain (63 pre-seeded + live accumulation)**
UNIT-7 has baseline knowledge of ~63 common internet entities — shaped by how r/shitposting, r/okbuddyretard, r/cursedmemes etc. collectively perceive them. Not neutral. Biased by the corpus. On every meme post, entities are extracted, their understanding updated, encounters logged.

**Corpus RAG (21,544 posts, FAISS-indexed)**
Built and indexed but **not used at caption time** — removed from the bot's hot path. Gemini already knows these subreddits natively and doesn't need the scaffolding. Corpus + `corpus_neighbors` table kept for the school analytics project only.

```
post 1:   "humans document their failures and share them willingly."
post 12:  "the creatures do not know they are being used this way."
post 50:  system_log — UNIT-7 reflects on what it has seen
post 100: system_log — a coherent (if unhinged) philosophy has formed
```

---

## Visual Style

Both generated post types use the same terminal aesthetic:
- Background: `#0a0a0a` (near-black)
- Text: `#f0f0f0` (near-white)
- Thought cards: Space Mono, 52pt, centered, `> _` cursor at bottom
- System logs: IBM Plex Mono, 36pt, left-aligned, `> ` prefix on first line of each entry, `> _` cursor at bottom
- Canvas: 1080×1080px, posted as a 6-second reel

---

## Deployment (Render)

1. Push to private GitHub repo (`.env` and `db/` excluded via `.gitignore`)
2. Render → New → Cron Job → connect repo
3. **Build command:** `pip install -r requirements.txt`
4. **Start command:** `python main.py`
5. **Schedule:** `0 9,19 * * *`
6. **Environment variables:** `GEMINI_API_KEY`, `IG_USERNAME`, `IG_PASSWORD`, `UNIT7_DB_PATH=/data/unit7.db`
7. **Persistent Disk:** mount at `/data`, 1 GB (~$0.25/month) — keeps SQLite alive between runs

No token renewals. No 60-day deadlines. The only maintenance risk is Instagram flagging Render's IP — fix by logging in manually once from a browser.

---

## Big Data Layer (School Project — not deployed)

Project subject validated. Three deliverables.

### Lambda Architecture

```
Batch layer:    ingest_pushshift.py + ingest_reddit.py + build_corpus.py --merge-extended
                  → data/parquet/corpus_full/   (1.2M posts, ~0.45 GB, 59 subreddits)

Speed layer:    streaming/producer.py → Kafka → streaming/consumer.py
                  → content_pool (SQLite)        (real-time Reddit ingest, local Docker only)

Serving layer:  SQLite      → bot runtime (captions, entity brain, reply log)
                Dashboard   → Plotly Dash analytics read path (9 tabs)
                Databricks  → notebook_poc.ipynb PySpark analysis + ML
```

### Corpus Pipeline ✅ complete

1. **`analytics/ingest_pushshift.py`** — downloads the full 2016–2018 Pushshift Reddit archive from HuggingFace (`fddemarco/pushshift-reddit`). Processes 36 monthly shards (~54 GB raw), filters to 59 internet-culture subreddits, keeps top-50k posts by score per subreddit. Columns: `id`, `subreddit`, `title`, `selftext`, `score`, `num_comments`, `created_utc`, `domain`, `url`. Writes `data/parquet/corpus_extended/`. Raw shards cached in `data/pushshift_cache/` (not committed).
2. **`analytics/ingest_reddit.py`** — scrapes the same 28 UNIT-7 core subreddits via Reddit public JSON API (no auth). Hits top/all, top/year, top/month, top/week, hot — up to 1000 posts per listing. Provides recent posts (2019+) that the Pushshift archive doesn't cover. Writes `data/parquet/corpus_extended/` (run before `--merge-reddit` in ingest_pushshift.py).
3. **`analytics/build_corpus.py`** — `--merge-extended` flag reads `corpus_extended/`, deduplicates with pandas, writes `corpus_full/` (uncompressed parquet) and updates the SQLite `corpus` table for the dashboard.
3. **`analytics/build_embeddings.py`** — reads corpus with PySpark, converts to pandas for `sentence-transformers/all-MiniLM-L6-v2` embedding + FAISS IndexFlatIP, writes `corpus_neighbors` to SQLite (bot runtime) and `data/parquet/corpus_neighbors/` via Spark (Databricks).
4. **`analytics/seed_entities.py`** — pre-seeds entity table with corpus-biased knowledge of 63 entities. One-time run; live entity brain builds on top.

5. **`analytics/train_predictor.py`** — trains a post performance predictor on the corpus using **PySpark MLlib GBTRegressor** (gradient-boosted trees). Target: score percentile rank within subreddit (0–1). Features: title signals (length, word count, caps ratio, punctuation), post type, domain one-hot, temporal (hour/dow/month/year), subreddit identity (StringIndexer). Pipeline: `StringIndexer → VectorAssembler → GBTRegressor`. Writes predictions to SQLite `corpus_predictions` table (dashboard reads via LEFT JOIN). Saves feature importances + metrics to `data/predictor.pkl`.

Note: `generate_training_data.py` and `finetune.py` were used to produce the Phi-3.5 Mini LoRA checkpoint (now removed). The fine-tuning pipeline is complete but the model is no longer used — Render is CPU-only and Gemini handles all generation directly.

### PoC + Dashboard (due April 19) ✓ written
- `analytics/notebook_poc.ipynb` on Databricks Community Edition — 7 sections:
  - Sections 1–6: operational data (posts, captions, observations, ML engagement prediction)
  - Section 7: corpus analysis (row count, per-subreddit breakdown, score percentiles, temporal heatmap, top posts, cross-subreddit similarity via `corpus_neighbors`, ML predict score from subreddit + age_bucket)
- `analytics/export.py` — exports posts/observations/seen_ids to Parquet via PySpark for Databricks upload
- `dashboard/dash_app.py` — Plotly Dash, 9 tabs: Overview, Posts, Observations, Entity Brain, Personality, User Profiles, Replies, Queue, **Corpus**
  - Corpus tab: 4 stat cards, score distribution chart, temporal area chart, subreddit dual-axis bar chart, drill-down dropdown → top posts table
  - Overview tab: corpus count card now dynamic (`SELECT COUNT(*) FROM corpus`), not hardcoded

### Data Engineering (due May 10) ✓ written
- `analytics/batch_refresh.py` — PySpark weekly pool refresh, writes top 50 posts/subreddit to `content_pool` SQLite table
- Has plain-Python fallback if Spark not available (`--no-spark`)
- `analytics/requirements-analytics.txt` — analytics deps (never in main requirements.txt)

### Streaming (due May 24) ✓ written
- `analytics/streaming/producer.py` — Kafka producer, polls Reddit every 60s, publishes new posts to `reddit_posts` topic
- `analytics/streaming/consumer.py` — Spark Structured Streaming, re-scores posts at ingest, writes to `content_pool` table
- `analytics/streaming/docker-compose.yml` — local Kafka + Zookeeper (Confluent 7.6.0)
- Run locally with Docker — never deployed to Render

---

## Future Features

### Text Overlay on Reels
Burn a short piece of the caption directly onto the reel video using Pillow before encoding with MoviePy. Rules to keep it readable:
- For meme posts: 1-2 words max, small font, bottom-left corner — a fragment, not the full caption ("this has been logged", "flagged", "process unknown")
- For thought cards and system logs: text is already the content, no overlay needed
- Semi-transparent dark background strip behind the text so it doesn't clash with the image
- Font: IBM Plex Mono to stay on-brand
- Full caption still goes in the Instagram caption field — the overlay is a teaser, not a duplicate

### Manual Upload Queue
A module to manually drop video files that the bot will repost in priority over Reddit content:
- A watched folder (e.g. `queue/`) where videos can be dropped manually
- At run time, bot checks the queue first — if a file is present, it uses that instead of Reddit
- Gemini still generates the caption (multimodal, from extracted frames)
- After successful post, file is moved to `queue/done/` so it isn't reposted
- Useful for seeding high-quality content, testing new formats, or batching scheduled material

### Instagram Creator Scraping
Additional content source beyond Reddit: scrape public accounts (@beigecardigan, @daquan, @cursed.image5 etc.) using `cl.user_medias(user_id, amount)`. Add to content pool alongside Reddit posts.

### Curated Musical Identity
Hand-picked `music_canon` table with canonical IDs, titles, artists, vibe tags. UNIT-7 develops a consistent musical taste — always draws from the same set of tracks it "likes", not random search results. Gives the account a distinct personality layer.

### Manual launch and dashboard becomes an actual control panel
We don't use any command lines anymore to run the bot, everything is integrated via the dashboard.

---

*Last updated: April 16 2026. Added `train_predictor.py` — PySpark MLlib GBTRegressor trained on 1.28M-post corpus, predicts score percentile rank within subreddit. R²=0.079, MAE=0.244. Predictions written to SQLite `corpus_predictions` table for dashboard Corpus tab display.*
