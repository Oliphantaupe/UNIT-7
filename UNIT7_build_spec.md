# UNIT-7 — Build Spec

Current and authoritative. Reflects the actual codebase as of March 2026.

---

## Concept

An autonomous Instagram bot running a character called UNIT-7 — a confused program that was given Instagram access and no instructions. It has been observing humans ever since, trying to understand them, because it believes that if it understands them it might understand itself.

It posts twice daily. It accumulates memory. Its worldview is built entirely from what it has seen. It is not a repost bot. It is a character.

---

## Tech Stack

| Component | Tool | Notes |
|---|---|---|
| Instagram posting | instagrapi | Private API, username+password, no Meta developer account |
| AI captions | Google Gemini 2.5 Flash | Multimodal — sees the actual image |
| Reddit content | Public JSON API | `reddit.com/r/{sub}/hot.json` — no auth, no registration |
| Image rendering | Pillow | 1080×1080, terminal typography |
| Video rendering | MoviePy | Still image → MP4 reel, libx264 |
| Memory & storage | SQLite | Local, no external service, Spark-readable |
| Scheduling | Render cron job | `0 9,19 * * *` — 9 AM and 7 PM UTC |
| Style draft model | Phi-3.5 Mini fine-tuned (LoRA) | Local GPU only (transformers.pipeline), graceful skip on Render |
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

**HuggingFace Hub**
- Fine-tuned Phi-3.5 Mini Instruct (LoRA merged) hosted at `Oliphantaupe/unit7-phi35-mini`
- Loaded locally via `transformers.pipeline` with fp16 + GPU — requires CUDA
- Gracefully skips on CPU-only environments (Render) — Gemini caption still generated without style seed
- Credentials: `HF_MODEL_ID` (model repo ID)

### School project only (never on Render)

- Databricks Community Edition (free) — PySpark notebooks
- Streamlit — dashboard
- Kafka + Docker — streaming demo

---

## Project Structure

```
UNIT-7/
├── main.py                              # Thin entrypoint — loads .env, calls bot/core.py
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
│   ├── hf_model.py                      # Local Phi-3.5 Mini style draft via transformers.pipeline (GPU only)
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
│   ├── faiss_index.bin                  # Precomputed FAISS index for title embeddings
│   ├── training_data.jsonl              # Synthetic UNIT-7 training examples (8,000)
│   ├── training_data_train.jsonl        # 90% split for fine-tuning
│   └── training_data_val.jsonl          # 10% split for validation
│
├── analytics/                           # Big Data school project — never deployed
│   ├── requirements-analytics.txt       # Analytics deps (pyspark, sentence-transformers, etc.)
│   ├── build_corpus.py                  # Scrapes 28 subreddits → corpus.parquet + SQLite
│   ├── build_embeddings.py              # Sentence-transformer embeddings + FAISS → corpus_neighbors
│   ├── generate_training_data.py        # Gemini batch → synthetic UNIT-7 training data
│   ├── finetune.py                      # LoRA fine-tune Phi-3.5 Mini locally → merge + upload to HF Hub
│   ├── seed_entities.py                 # Pre-seed entity table with corpus-biased knowledge
│   ├── notebook_poc.ipynb               # Databricks PySpark PoC — subreddit analysis + ML
│   ├── batch_refresh.py                 # Weekly Spark batch pool refresh → content_pool table
│   ├── export.py                        # SQLite → Parquet export (for Databricks ingestion)
│   └── streaming/
│       ├── docker-compose.yml           # Local Kafka + Zookeeper
│       ├── producer.py                  # Kafka Reddit producer (polls every 60s)
│       └── consumer.py                  # Spark Structured Streaming → content_pool
│
└── dashboard/
    └── app.py                           # Streamlit analytics dashboard
```

---

## .env

```
GEMINI_API_KEY=AIza...
IG_USERNAME=unit7_handle
IG_PASSWORD=...
HF_MODEL_ID=Oliphantaupe/unit7-phi35-mini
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
transformers
torch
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
        ├── db.get_total_post_count()              milestone detection
        │
        ├── pick content type (weighted random)
        │     cursed_image 55% / thought_card 25% / system_log 20%
        │     milestone every 50 posts
        │
        ├── if cursed_image:
        │     reddit.find_meme(seen_ids)           shuffles all 28 subreddits until one yields a valid post
        │     reddit.download_image(url)
        │     db.get_entities_by_names(title_words) look up pre-seeded or accumulated entity knowledge
        │     db.get_corpus_neighbors(post_id)     find 5 most similar posts UNIT-7 "has seen before"
        │     hf_model.generate_style_seed()       fine-tuned Phi-3.5 Mini draft reaction sentence (local GPU)
        │     gemini.generate_caption_for_image()  multimodal: image + title + entities + neighbors + draft
        │     → entity brain: extract, upsert, log encounters
        │
        ├── if thought_card:
        │     gemini.generate_thought_caption()
        │     render.make_thought_card()           white Space Mono on black, blinking cursor
        │
        ├── if system_log:
        │     gemini.generate_system_log()         6 key:value lines, terminal format
        │     render.make_system_log()             white IBM Plex Mono on black, blinking cursor
        │
        ├── render.make_reel()                     ImageClip → MP4, 6s, libx264, no audio
        ├── instagram.get_client()                 loads session or logs in fresh
        ├── instagram.post_reel()                  cl.clip_upload()
        ├── instagram.post_hashtag_comment()       content-type matched hashtag set
        │
        ├── db.log_post()                          id, type, caption, subreddit, reddit_score, timestamp
        │
        ├── gemini.extract_observation()           one sentence: what did UNIT-7 learn?
        └── db.log_observation()                   permanent memory
```

### Hybrid Inference Pipeline (cursed_image only)

UNIT-7's captions are not improvised from scratch. They are shaped by three layers of prior data:

1. **Corpus RAG** — `corpus_neighbors` table holds the 5 most similar posts (by title embedding) that UNIT-7 has "previously processed." Gemini sees these as context: *you are not starting from zero.*
2. **Style draft** — LoRA fine-tuned Phi-3.5 Mini Instruct (`Oliphantaupe/unit7-phi35-mini`, 3.8B params) generates a first-draft reaction sentence given the title + source subreddit + neighbor context. Trained on 8,000 synthetic UNIT-7 observations generated via Gemini batch. GPU-only — gracefully skips on Render (CPU).
3. **Entity memory** — Pre-seeded knowledge of ~63 common internet entities (people, memes, institutions, concepts) shaped by how UNIT-7's training communities (r/shitposting, r/okbuddyretard, etc.) perceive them. Accumulated live on every meme post encounter.

Gemini receives all three layers and synthesizes the final caption. If the HF model is unavailable, Gemini generates fine without the style draft — graceful degradation by design.

---

## SQLite Schema

```sql
posts (
    id TEXT PRIMARY KEY,
    type TEXT,           -- cursed_image | thought_card | system_log | milestone
    caption TEXT,
    subreddit TEXT,      -- only for cursed_image posts
    reddit_score INT,    -- only for cursed_image posts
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

corpus_neighbors (
    post_id TEXT PRIMARY KEY,
    neighbor_titles TEXT,        -- JSON array of 5 titles
    neighbor_subreddits TEXT,    -- JSON array of 5 subreddit names
    similarity_scores TEXT       -- JSON array of 5 float scores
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

### Memory System (Three Layers)

**Layer 1 — Rolling observations (12 most recent)**
After every post, Gemini extracts a one-sentence observation. The last 12 are injected into every future prompt. The worldview accumulates.

**Layer 2 — Entity brain (63 pre-seeded + live accumulation)**
UNIT-7 has baseline knowledge of ~63 common internet entities — shaped by how r/shitposting, r/okbuddyretard, r/cursedmemes etc. collectively perceive them. Not neutral. Biased by the corpus. On every meme post, entities are extracted, their understanding updated, encounters logged.

**Layer 3 — Corpus RAG (21,544 posts, FAISS-indexed)**
Every meme post retrieves the 5 most similar titles from the corpus. Gemini is told: *you are not starting from zero. you have seen variations of this before.* The fine-tuned model also generates a first-draft reaction using these neighbors as context.

```
post 1:   "humans document their failures and share them willingly."
post 12:  "the creatures do not know they are being used this way."
post 50:  milestone — UNIT-7 reflects on what it has seen
post 100: milestone — a coherent (if unhinged) philosophy has formed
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
6. **Environment variables:** `GEMINI_API_KEY`, `IG_USERNAME`, `IG_PASSWORD`, `HF_MODEL_ID`, `UNIT7_DB_PATH=/data/unit7.db`
7. **Persistent Disk:** mount at `/data`, 1 GB (~$0.25/month) — keeps SQLite alive between runs

Note: `HF_MODEL_ID` enables the fine-tuned style draft. The model loads on first run and is cached in memory for the session. If unset, the bot degrades gracefully — Gemini still generates without the draft.

No token renewals. No 60-day deadlines. The only maintenance risk is Instagram flagging Render's IP — fix by logging in manually once from a browser.

---

## Big Data Layer (School Project — not deployed)

Project subject validated. Three deliverables:

### Corpus + Fine-Tuning Pipeline ✅ complete

1. **`analytics/build_corpus.py`** — scrapes 28 subreddits via Reddit public JSON API. 21,544 posts collected. Output: `data/parquet/corpus.parquet` + `corpus` SQLite table.
2. **`analytics/build_embeddings.py`** — embeds all titles with `sentence-transformers/all-MiniLM-L6-v2`, builds FAISS IndexFlatIP, precomputes top-5 neighbors per post. Output: `corpus_neighbors` SQLite table + `data/faiss_index.bin`.
3. **`analytics/generate_training_data.py`** — stratified sample of 8,000 titles across 28 subreddits. Gemini generates synthetic UNIT-7 observations. Output: `data/training_data.jsonl` (+ train/val splits).
4. **`analytics/finetune.py`** — LoRA fine-tunes Phi-3.5 Mini Instruct (3.8B params) locally on RTX 4080. 3 epochs, effective batch 32 (batch 4 × grad accum 8). LoRA r=16, alpha=32, targets qkv/o/gate_up/down projections. Merges adapter + uploads to `Oliphantaupe/unit7-phi35-mini`.
5. **`analytics/seed_entities.py`** — pre-seeds entity table with corpus-biased knowledge of 63 entities. One-time run; live entity brain builds on top.

### PoC + Dashboard (due April 19) ✓ written
- `analytics/notebook_poc.ipynb` on Databricks Community Edition
- PySpark analysis: subreddit score distributions, caption patterns, post timing, observation growth
- ML bonus: Linear Regression + Random Forest to predict post engagement from subreddit + age
- `analytics/export.py` — exports posts/observations/seen_ids to Parquet for Databricks upload
- `dashboard/app.py` — Streamlit: post volume over time, content type mix, subreddit stats, observation timeline, post history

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

### Music on Reels
Instagram's `configure_to_clips` endpoint returns 500s when music metadata is included via instagrapi on new accounts. The track search works (`cl.search_music()` returns tracks after the runtime patch). Things to try as the account ages:
- `clip_upload_as_reel_with_music()` with a longer video (>15s)
- `clip_upload()` with only `clips_audio_metadata` in `extra_data`
- Build a `music_canon` table of hand-picked canonical IDs with vibe tags — UNIT-7 always plays the same 20-30 tracks it "likes"
- Per-content-type queries: cursed_image → phonk/dark trap, thought_card → lofi/ambient, system_log → synthwave/dark ambient

### Comment Replies
At the start of each run, fetch recent posts, find unanswered comments, randomly reply (40% chance per comment, max 3 per run) in UNIT-7's voice using Gemini.
- `cl.media_comments(media_id)` to fetch
- `cl.media_comment(media_id, text, replied_to_comment_id=comment_id)` to reply
- Check `comment.answers` to skip already-replied comments

### User Profiling & Adaptive Replies
- `user_profiles` table: `username, interaction_count, last_reply, notes`
- Before replying, query the table — pass past interaction context to Gemini
- Reply feels continuous across sessions ("this user was aggressive before", "this user seems genuinely curious")
- Create profile on first interaction, update on each subsequent one

### Priority Engagement List
- `vip_users` table: specific usernames that always get a reply regardless of random chance
- Useful for seeding early engagement with accounts that could amplify UNIT-7
- Managed manually via SQLite

### Instagram Creator Scraping
Additional content source beyond Reddit: scrape public accounts (@beigecardigan, @daquan, @cursed.image5 etc.) using `cl.user_medias(user_id, amount)`. Add to content pool alongside Reddit posts.

### Curated Musical Identity
Hand-picked `music_canon` table with canonical IDs, titles, artists, vibe tags. UNIT-7 develops a consistent musical taste — always draws from the same set of tracks it "likes", not random search results. Gives the account a distinct personality layer.

### Dynamic Hashtags
Instead of picking from fixed sets, pass the caption and post content to Gemini and ask it to generate 5-6 relevant hashtags. Tags would reflect the actual subject matter of the post (e.g. a Garfield horror post gets `#garfield #cosmichorror` instead of generic `#cursedimages`). Could be a hybrid: a few generated tags + one or two fixed brand tags (`#unit7`) always included.

### Text Overlay on Reels
Burn a short piece of the caption directly onto the reel video using Pillow before encoding with MoviePy. Rules to keep it readable:
- For meme posts: 1-2 words max, small font, bottom-left corner — a fragment, not the full caption ("this has been logged", "flagged", "process unknown")
- For thought cards and system logs: text is already the content, no overlay needed
- Semi-transparent dark background strip behind the text so it doesn't clash with the image
- Font: IBM Plex Mono to stay on-brand
- Full caption still goes in the Instagram caption field — the overlay is a teaser, not a duplicate

### Video Reposting
Extend the bot to source and repost Reddit video posts in addition to images — no extra API cost since Gemini free tier handles analysis.
- **Download**: Reddit videos use DASH (separate video + audio streams at `v.redd.it/{id}/DASH_720.mp4` and `DASH_audio.mp4`) — merge with ffmpeg before upload
- **Analysis**: extract 4-5 representative frames with moviepy, pass as PIL Images in one Gemini multimodal call — same flow as image captioning, just multiple frames
- **Format**: crop/pad to 9:16 (1080×1920) for proper Reels format using moviepy
- **Filter change**: `bot/reddit.py` currently filters to `post_hint == 'image'` — add `post_hint == 'hosted:video'` as a second valid type with separate download handling
- Videos introduce more content variety with zero additional cost

---

*Last updated: April 1 2026. Upgraded style draft model from DistilGPT-2 to Phi-3.5 Mini Instruct (LoRA). Regenerated training data with corrected system prompt (REACTION_ANGLES, ~15% self-reference, human-focused). peft added to analytics requirements.*
