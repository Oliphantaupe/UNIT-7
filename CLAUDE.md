# UNIT-7 — Claude Instructions

## Git commits

Never add `Co-Authored-By` or any Claude/Anthropic attribution to commit messages.

## Always do this at the start of any session

Read `UNIT7_build_spec.md` before implementing anything. It is the single source of truth for architecture, tech stack, character rules, and planned work. Do not guess at decisions already made there.

## After implementing anything

Update `UNIT7_build_spec.md`:
- If a Future Feature was built → move it into the relevant section (Architecture, Visual Style, etc.) and remove it from Future Features
- If a new file was added → add it to the Project Structure tree with a one-line comment
- If the SQLite schema changed → update the SQLite Schema section
- If a dependency was added → update the requirements.txt section
- Always update the `*Last updated*` date at the bottom

## When the plan changes

Update `UNIT7_build_spec.md` Future Features or Big Data Layer sections to reflect the new direction. Keep it current so the next session doesn't have to reconstruct context.

## Key architectural decisions (do not revisit without asking)

- **instagrapi** for Instagram — no Meta developer account, no tokens
- **Gemini 2.5 Flash** with `thinking_budget=0` — prevents response truncation
- **SQLite** for all persistence — replaces Google Sheets entirely
- **Public Reddit JSON** — no auth, no PRAW
- **Gemini 2.5 Flash only** — no local model; Render is CPU-only and all AI generation goes through Gemini
- **Corpus RAG** — built and FAISS-indexed (21,544 posts) but **not used at caption time**. Kept for school analytics (PySpark/Databricks). Do not re-add to caption pipeline — Gemini knows the subreddits natively.
- **Entity brain** — `analytics/seed_entities.py` pre-seeds ~63 entities with corpus-biased knowledge; live accumulation builds on top each run
- Music: bake audio via `track_download_by_url` + moviepy, then `clip_upload` with correct nested `clips_audio_metadata` format (NOT `clip_upload_as_reel_with_music`)
- Big Data layer (analytics/, dashboard/) is **never deployed to Render** — school project only
- Render Persistent Disk at `/data` for SQLite on the live server

## Character rules (do not change without asking)

- Always lowercase
- No deliberate typos
- Max two sentences per caption
- Dry, deadpan, existential confusion — not performed, not dramatic
- Never mentions real AI products by name
- Hashtags go in first comment only, never in the caption
