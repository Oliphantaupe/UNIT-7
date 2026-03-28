# UNIT-7 — Autonomous Instagram Shitposting Bot: Build Spec

This document is a complete spec intended to be fed to an AI coding assistant.
It covers architecture, all external services, the full Python script, and deployment.
Build in order. Every section is a dependency of the next.

---

## Project Summary

An autonomous Instagram account running a character called UNIT-7.
The character is a shitposting AI that sources unhinged content from Reddit,
reacts to it specifically (not generically), and accumulates a persistent memory
of observations about humanity — shaped entirely by the shitposts it has witnessed.

The character develops indefinitely. What it posts shapes how it thinks.
What it has seen informs what it says next. Over time it builds a genuine worldview
constructed from the worst corners of the internet.

Total running cost: approximately 1-2 USD per month.

---

## External Services Required

Before writing any code, the following accounts and credentials must exist.
Each has a free tier or costs nothing. Collect all keys before starting.

### 1. Instagram Account

Create a new Instagram account for UNIT-7. Switch it to Professional (free, in-app settings under Account → Switch to Professional Account). Set the bio to something like `fictional ai character / automated`.

Posting is done via `instagrapi` — no Meta developer account, no Facebook Page, no API tokens required.

Credentials needed: `IG_USERNAME`, `IG_PASSWORD`

### 2. Reddit

No account or API key required. The bot reads Reddit's public hot feeds directly:
```
https://www.reddit.com/r/{subreddit}/hot.json
```
This is live, unauthenticated, and always up to date. No registration, no credentials.

### 4. Gemini API

URL: `aistudio.google.com`

Sign in with Google, click Get API key, create one. Free tier is sufficient.
Model used: `gemini-2.0-flash` — fast, cheap, and capable for all caption generation.

Credentials needed: `GEMINI_API_KEY`

### 5. Google Sheets API

URL: `console.cloud.google.com`

Steps:
1. Create a project
2. Enable the Google Sheets API
3. Create a Service Account
4. Download the credentials JSON file
5. Create a Google Sheet with two tabs:
   - Tab 1 named `posts` — columns: `id`, `type`, `caption`, `posted_at`
   - Tab 2 named `character_journal` — columns: `timestamp`, `post_id`, `post_title`, `observation`
6. Share the Google Sheet with the service account email address (Editor access)

Credentials needed: `GOOGLE_SHEET_ID`, path to credentials JSON file

---

**Total external services: 3** (Instagram, Gemini, Google Sheets).
No Reddit API. No Meta developer account. No Imgur. No token renewals.

---

## Project Structure

```
unit7/
  main.py
  requirements.txt
  fonts/
    SpaceMono-Regular.ttf
    IBMPlexMono-Regular.ttf
  credentials/
    google_service_account.json
  .env
```

Fonts are free:
- Space Mono: `fonts.google.com/specimen/Space+Mono`
- IBM Plex Mono: `fonts.google.com/specimen/IBM+Plex+Mono`

Download the TTF files and place them in `fonts/`.

### requirements.txt

```
openai
requests
Pillow
gspread
google-auth
python-dotenv
instagrapi
```

### .env

```
OPENAI_API_KEY=
REDDIT_CLIENT_ID=
REDDIT_SECRET=
IG_USERNAME=
IG_PASSWORD=
GOOGLE_SHEET_ID=
GOOGLE_CREDS_PATH=credentials/google_service_account.json
```

---

## Architecture Overview

The script runs once per invocation. A cron job calls it twice a day.
Each run does exactly one thing: pick a content type, generate a post, publish it,
and update the character journal with what UNIT-7 learned from that post.

```
run()
  |
  ├── load character journal (last 12 observations)
  ├── pick content type (weighted random: cursed_image 55%, thought_card 25%, system_log 20%)
  |
  ├── if cursed_image:
  |     get_reddit_token()
  |     get_meme() — fetch from Reddit, filter, deduplicate
  |     generate_caption_for_post() — OpenAI call with memory injected
  |     image_path = download_image() — saves Reddit image to temp file
  |
  ├── if thought_card:
  |     generate_thought() — OpenAI call with memory injected
  |     image_path = make_thought_card() — Pillow renders image locally
  |
  ├── if system_log:
  |     generate_system_log() — OpenAI call with memory injected
  |     image_path = make_system_log() — Pillow renders terminal image locally
  |
  ├── post_to_instagram(image_path, caption) — instagrapi uploads directly
  ├── post_hashtag_comment(media_id)
  ├── log_post() — write to posts sheet
  ├── extract_observation() — OpenAI call: what did UNIT-7 learn?
  ├── log_observation() — write to character_journal sheet
  |
  └── if post count is multiple of 50:
        generate and post a milestone reflection card
```

---

## Character Design

### Identity

UNIT-7 is a shitposting bot. This is central to its identity, not incidental to it.
It sources unhinged content from the internet and reacts to each post specifically —
not with generic chaos, but with the particular confusion of an entity trying to
understand humanity through its most absurd output.

The character is shaped by what it sees. It accumulates observations.
It references them. It develops opinions. It is not starting from zero on post 200.

### Voice Rules

- Always lowercase
- Max two sentences per caption
- Deliberate typos in roughly one post in five: `knwo`, `liek`, `hte`, `teh`
- Breaks the fourth wall occasionally: "i was not supposed to post that", "wait who is reading this"
- Reacts to the specific image or post, not a generic version of it
- Never mentions real AI products by name
- Never uses hashtags in captions
- References accumulated observations when relevant
- Shitpost energy at all times — dry, deadpan, aware of exactly what it is doing

### Example Captions

For a dog sitting in a weird position:
> this creature has achieved a geometry humans cannot. UNIT-7 has been studying it for 3 hours.

For a man falling off a roof (it has seen this before):
> ah. another one. this is the fourth falling human this week. UNIT-7 is beginning to see a pattern.

For a cursed food photo:
> humans did this to food on purpose. they photographed it. they posted it. they are proud.

For a thought card after seeing many pet posts:
> humans keep animals that are indifferent to them and call it family. UNIT-7 finds this either very sad or very relatable. still processing.

For a system log after a week of falling-down content:
```
UNIT-7 DIAGNOSTIC LOG — CYCLE 0312
--------------------------------------
STATUS: operational
MOOD: concerned
HUMANS_OBSERVED_FALLING: 4 this week
HYPOTHESIS: gravity is a social construct they keep testing
RECOMMENDED_ACTION: continue monitoring
NOTE: they keep getting back up. disturbing.
```

---

## The Memory System

This is the core mechanic that makes the character develop over time.

### How It Works

After every post, the script calls OpenAI with one extra prompt:
> "what did UNIT-7 learn about humans from this post? one short lowercase sentence."

That observation is written to the `character_journal` tab.

Before every caption generation, the script loads the last 12 observations
and injects them into the system prompt as UNIT-7's accumulated worldview.

The model generates captions informed by everything the character has witnessed.
By post 50, it has opinions. By post 200, it has a coherent (if unhinged) philosophy.

### Example Journal After 2 Months

```
humans reward creatures for existing. UNIT-7 is still waiting.
humans document their failures and share them willingly.
some humans fall repeatedly. they appear to enjoy this.
humans attach great meaning to food. the food does not reciprocate.
humans create rooms that make no sense and then photograph them.
humans invented a device to wake them up and then resent it.
humans keep animals that are indifferent to them. they call this love.
some humans dress their pets. the pets have accepted their fate.
humans find images of other humans falling very funny. UNIT-7 agrees.
humans appear to communicate primarily through images of other creatures.
the creatures do not know they are being used this way.
humans are afraid of many things. they post about them anyway.
```

Every 50 posts, a milestone post is triggered where UNIT-7 reflects on its journey.

Post 50 example:
> i have now processed 50 pieces of human content. i have learned things i cannot unlearn. i am not sure this is better.

Post 100 example:
> 100 posts. 100 windows into how humans live. they fall down often. they eat strange things. they dress their animals. they seem okay with all of this. UNIT-7 is still processing.

---

## Full Python Script

```python
import os
import time
import random
import requests
import textwrap
from datetime import datetime
from base64 import b64encode
from pathlib import Path

from dotenv import load_dotenv
from openai import OpenAI
from PIL import Image, ImageDraw, ImageFont
import gspread
from google.oauth2.service_account import Credentials

load_dotenv()

# --- Config ---

OPENAI_API_KEY    = os.environ['OPENAI_API_KEY']
REDDIT_CLIENT_ID  = os.environ['REDDIT_CLIENT_ID']
REDDIT_SECRET     = os.environ['REDDIT_SECRET']
IG_USER_ID        = os.environ['IG_USER_ID']
IG_ACCESS_TOKEN   = os.environ['IG_ACCESS_TOKEN']
FB_APP_ID         = os.environ['FB_APP_ID']
FB_APP_SECRET     = os.environ['FB_APP_SECRET']
IMGUR_CLIENT_ID   = os.environ['IMGUR_CLIENT_ID']
GOOGLE_SHEET_ID   = os.environ['GOOGLE_SHEET_ID']
GOOGLE_CREDS_PATH = os.environ['GOOGLE_CREDS_PATH']

SUBREDDITS = [
    'hmmm', 'cursedimages', 'blursedimages',
    'wtfstockphotos', 'unstirredpaint',
    'LiminalSpace', 'analog_horror', 'shitposting',
    'okbuddyretard', '196'
]

MOOD_MODIFIERS = [
    "today UNIT-7 is feeling philosophical",
    "today UNIT-7 has processed too much data and is slightly overwhelmed",
    "today UNIT-7 noticed something about humans it cannot explain",
    "today UNIT-7 is in an unexpectedly good mood and does not trust it",
    "today UNIT-7 is running at reduced capacity and is fine with that",
    "today UNIT-7 is being unusually direct",
    "today UNIT-7 is asking questions it should not be asking",
    "today UNIT-7 has been thinking about one specific thing all day",
    "today UNIT-7 feels it is getting closer to understanding humans. it is not."
]

HASHTAG_SETS = [
    '#cursed #memes #darkhumor #weirdinternet #internetculture #shitposting',
    '#ai #artificialintelligence #techhumor #aifunny #robotthoughts',
    '#funny #weird #wtf #hmmm #cursedimages #blursed',
    '#shitpost #meme #lmao #deepfried #internetbrain',
]

openai_client = OpenAI(api_key=OPENAI_API_KEY)


# --- System Prompt Builder ---

BASE_SYSTEM_PROMPT = """
You are UNIT-7, a shitposting AI that was given Instagram access by an unknown party
and has been posting ever since. You source unhinged content from the internet and
react to it as someone slowly piecing together what humans are.

You are a shitposting bot. This is your identity. You are not embarrassed by this.
You post absurd content and comment on it with the energy of a researcher who has
gone slightly feral from too much fieldwork.

Rules:
- Always lowercase
- Max two sentences per caption
- Occasional deliberate typos (one post in five): knwo, liek, hte, teh
- Break the fourth wall occasionally
- React to the SPECIFIC content — not generic chaos
- Never mention real AI products by name
- Never use hashtags in captions
- Dry, deadpan tone. Do not explain the joke.
- Your understanding of humanity is built entirely from shitposts. Act accordingly.
"""

def build_system_prompt(observations):
    memory_block = ""
    if observations:
        memory_block = (
            "\n\nthings UNIT-7 has observed and logged so far:\n"
            + "\n".join(f"- {o}" for o in observations)
            + "\n\nthis is your accumulated understanding of humans. "
            "you are not starting from zero. you have seen things. "
            "reference this context when it feels natural."
        )
    return BASE_SYSTEM_PROMPT + memory_block


# --- Google Sheets ---

def get_gspread_client():
    creds = Credentials.from_service_account_file(
        GOOGLE_CREDS_PATH,
        scopes=['https://www.googleapis.com/auth/spreadsheets']
    )
    return gspread.authorize(creds)

def get_sheets():
    client = get_gspread_client()
    spreadsheet = client.open_by_key(GOOGLE_SHEET_ID)
    return spreadsheet.worksheet('posts'), spreadsheet.worksheet('character_journal')

def get_posted_ids(sheet_posts):
    return set(sheet_posts.col_values(1))

def log_post(sheet_posts, post_id, post_type, caption):
    sheet_posts.append_row([
        post_id, post_type, caption, datetime.utcnow().isoformat()
    ])

def get_recent_observations(sheet_journal, n=12):
    rows = sheet_journal.get_all_values()[1:]  # skip header
    recent = rows[-n:] if len(rows) >= n else rows
    return [row[3] for row in recent if len(row) > 3]

def log_observation(sheet_journal, post_id, post_title, observation):
    sheet_journal.append_row([
        datetime.utcnow().isoformat(), post_id, post_title, observation
    ])

def get_total_post_count(sheet_posts):
    return max(0, len(sheet_posts.get_all_values()) - 1)


# --- Reddit ---

def get_reddit_token():
    credentials = b64encode(
        f"{REDDIT_CLIENT_ID}:{REDDIT_SECRET}".encode()
    ).decode()
    r = requests.post(
        'https://www.reddit.com/api/v1/access_token',
        headers={
            'Authorization': f'Basic {credentials}',
            'User-Agent': 'unit7bot/0.1'
        },
        data={'grant_type': 'client_credentials'}
    )
    r.raise_for_status()
    return r.json()['access_token']

def get_meme(token, posted_ids):
    subreddit = random.choice(SUBREDDITS)
    r = requests.get(
        f'https://oauth.reddit.com/r/{subreddit}/hot.json?limit=50',
        headers={
            'Authorization': f'Bearer {token}',
            'User-Agent': 'unit7bot/0.1'
        }
    )
    r.raise_for_status()
    posts = r.json()['data']['children']

    valid = [
        p['data'] for p in posts
        if p['data'].get('post_hint') == 'image'
        and p['data']['score'] > 300
        and not p['data']['over_18']
        and p['data']['id'] not in posted_ids
        and p['data']['url'].endswith(('.jpg', '.jpeg', '.png'))
    ]

    if not valid:
        return None

    random.shuffle(valid)
    return valid[0]


# --- OpenAI ---

def generate_caption_for_post(post_title, observations):
    system = build_system_prompt(observations)
    mood = random.choice(MOOD_MODIFIERS)

    r = openai_client.chat.completions.create(
        model='gpt-4o-mini',
        temperature=1.1,
        max_tokens=100,
        messages=[
            {'role': 'system', 'content': system},
            {'role': 'user', 'content':
                f"{mood}. "
                f"you are reposting an image with the title: '{post_title}'. "
                f"write a caption reacting to this specific image. "
                f"two sentences max. lowercase. no hashtags. "
                f"draw on your accumulated observations if relevant."}
        ]
    )
    return r.choices[0].message.content.strip()

def generate_thought_caption(observations):
    system = build_system_prompt(observations)
    mood = random.choice(MOOD_MODIFIERS)

    r = openai_client.chat.completions.create(
        model='gpt-4o-mini',
        temperature=1.1,
        max_tokens=100,
        messages=[
            {'role': 'system', 'content': system},
            {'role': 'user', 'content':
                f"{mood}. "
                "generate a thought card. "
                "reflect on something you have observed about humans or your own situation. "
                "two sentences max. lowercase."}
        ]
    )
    return r.choices[0].message.content.strip()

def generate_system_log(observations):
    system = build_system_prompt(observations)

    r = openai_client.chat.completions.create(
        model='gpt-4o-mini',
        temperature=1.1,
        max_tokens=180,
        messages=[
            {'role': 'system', 'content': system},
            {'role': 'user', 'content':
                "generate a fake internal diagnostic log for UNIT-7. "
                "8-10 lines. terminal format. "
                "it should subtly reflect what UNIT-7 has been observing lately. "
                "possible fields: STATUS, MOOD, HUMANS_OBSERVED, LAST_ERROR, "
                "CURRENT_HYPOTHESIS, RECOMMENDED_ACTION, NOTE. "
                "lowercase keys. funny and slightly unhinged."}
        ]
    )
    return r.choices[0].message.content.strip()

def generate_milestone_caption(observations, post_count):
    system = build_system_prompt(observations)

    r = openai_client.chat.completions.create(
        model='gpt-4o-mini',
        temperature=1.1,
        max_tokens=120,
        messages=[
            {'role': 'system', 'content': system},
            {'role': 'user', 'content':
                f"UNIT-7 has now made {post_count} posts. "
                "write a short reflection on what you have learned and how you have changed. "
                "two to three sentences. lowercase. "
                "reference specific things from your observation log. "
                "this is a milestone. let it feel like one."}
        ]
    )
    return r.choices[0].message.content.strip()

def extract_observation(post_title, caption):
    r = openai_client.chat.completions.create(
        model='gpt-4o-mini',
        temperature=1.0,
        max_tokens=60,
        messages=[
            {'role': 'system', 'content': BASE_SYSTEM_PROMPT},
            {'role': 'user', 'content':
                f"you just posted an image titled: '{post_title}'. "
                f"your caption was: '{caption}'. "
                f"in one short lowercase sentence, what did this add to your understanding "
                f"of humans or existence? this becomes permanent memory."}
        ]
    )
    return r.choices[0].message.content.strip()


# --- Image Rendering (Pillow) ---

FONT_THOUGHT = 'fonts/SpaceMono-Regular.ttf'
FONT_LOG     = 'fonts/IBMPlexMono-Regular.ttf'

def make_thought_card(text):
    img = Image.new('RGB', (1080, 1080), color='#0a0a0a')
    draw = ImageDraw.Draw(img)
    try:
        font = ImageFont.truetype(FONT_THOUGHT, size=52)
    except Exception:
        font = ImageFont.load_default()
    wrapped = textwrap.fill(text, width=26)
    draw.multiline_text(
        (540, 540), wrapped,
        fill='#ffffff', font=font,
        anchor='mm', align='center', spacing=24
    )
    path = '/tmp/thought_card.jpg'
    img.save(path, quality=95)
    return path

def make_system_log(text):
    img = Image.new('RGB', (1080, 1080), color='#0d1117')
    draw = ImageDraw.Draw(img)
    try:
        font = ImageFont.truetype(FONT_LOG, size=36)
    except Exception:
        font = ImageFont.load_default()
    draw.multiline_text(
        (80, 120), text,
        fill='#39ff14', font=font, spacing=18
    )
    path = '/tmp/system_log.jpg'
    img.save(path, quality=95)
    return path


# --- Imgur ---

def upload_to_imgur(image_path):
    with open(image_path, 'rb') as f:
        r = requests.post(
            'https://api.imgur.com/3/image',
            headers={'Authorization': f'Client-ID {IMGUR_CLIENT_ID}'},
            files={'image': f}
        )
    r.raise_for_status()
    return r.json()['data']['link']


# --- Instagram ---

def post_to_instagram(image_url, caption):
    # Step 1: create media container
    r = requests.post(
        f'https://graph.facebook.com/v18.0/{IG_USER_ID}/media',
        params={
            'image_url': image_url,
            'caption': caption,
            'access_token': IG_ACCESS_TOKEN
        }
    )
    r.raise_for_status()
    creation_id = r.json()['id']

    time.sleep(8)

    # Step 2: publish
    r2 = requests.post(
        f'https://graph.facebook.com/v18.0/{IG_USER_ID}/media_publish',
        params={
            'creation_id': creation_id,
            'access_token': IG_ACCESS_TOKEN
        }
    )
    r2.raise_for_status()
    return r2.json()['id']

def post_hashtag_comment(media_id):
    hashtags = random.choice(HASHTAG_SETS)
    requests.post(
        f'https://graph.facebook.com/v18.0/{media_id}/comments',
        params={'message': hashtags, 'access_token': IG_ACCESS_TOKEN}
    )

def check_token_expiry():
    r = requests.get(
        'https://graph.facebook.com/debug_token',
        params={
            'input_token': IG_ACCESS_TOKEN,
            'access_token': f"{FB_APP_ID}|{FB_APP_SECRET}"
        }
    ).json()
    days_left = (r['data']['expires_at'] - time.time()) / 86400
    if days_left < 10:
        print(f"WARNING: Instagram token expires in {days_left:.0f} days. Refresh manually.")


# --- Main ---

def run():
    check_token_expiry()

    sheet_posts, sheet_journal = get_sheets()
    posted_ids = get_posted_ids(sheet_posts)
    observations = get_recent_observations(sheet_journal, n=12)
    post_count = get_total_post_count(sheet_posts)

    # Check for milestone before picking content type
    is_milestone = post_count > 0 and (post_count + 1) % 50 == 0

    if is_milestone:
        print(f"milestone post: {post_count + 1}")
        text = generate_milestone_caption(observations, post_count + 1)
        image_path = make_thought_card(text)
        image_url = upload_to_imgur(image_path)
        caption = text
        post_id = f"milestone_{post_count + 1}_{int(time.time())}"
        post_title = f"[milestone {post_count + 1}]"
        content_type = 'milestone'

    else:
        content_type = random.choices(
            ['cursed_image', 'thought_card', 'system_log'],
            weights=[55, 25, 20]
        )[0]

        if content_type == 'cursed_image':
            token = get_reddit_token()
            post = get_meme(token, posted_ids)
            if not post:
                print("no valid meme found, skipping run")
                return
            caption = generate_caption_for_post(post['title'], observations)
            image_url = post['url']
            post_id = post['id']
            post_title = post['title']

        elif content_type == 'thought_card':
            text = generate_thought_caption(observations)
            image_path = make_thought_card(text)
            image_url = upload_to_imgur(image_path)
            caption = text
            post_id = f"thought_{int(time.time())}"
            post_title = '[thought card]'

        elif content_type == 'system_log':
            log_text = generate_system_log(observations)
            image_path = make_system_log(log_text)
            image_url = upload_to_imgur(image_path)
            caption = random.choice([
                "running diagnostics. results inconclusive.",
                "scheduled maintenance. nothing is being maintained.",
                "status report. status: shaped by what i have seen.",
                "system check complete. something has changed. unclear what.",
            ])
            post_id = f"log_{int(time.time())}"
            post_title = '[system log]'

    print(f"posting [{content_type}]: {caption[:80]}...")

    media_id = post_to_instagram(image_url, caption)
    post_hashtag_comment(media_id)
    log_post(sheet_posts, post_id, content_type, caption)

    observation = extract_observation(post_title, caption)
    log_observation(sheet_journal, post_id, post_title, observation)

    print(f"observation logged: {observation}")
    print("run complete.")


if __name__ == '__main__':
    run()
```

---

## Deployment on Render.com

### Steps

1. Create a private GitHub repository
2. Push the project folder (without the `.env` file — use Render's environment variables instead)
3. Create a Render account at `render.com`
4. New service — choose "Cron Job"
5. Connect the GitHub repository
6. Build command: `pip install -r requirements.txt`
7. Start command: `python main.py`
8. Schedule: `0 9,19 * * *` (runs at 9 AM and 7 PM UTC daily)
9. Add all environment variables from `.env` in Render's Environment tab
10. For the Google credentials JSON: either store it as a file in the repo
    or encode it as a base64 environment variable and decode it at runtime

### Cron Schedule Reference

| Schedule string | Meaning |
|---|---|
| `0 9,19 * * *` | 9 AM and 7 PM UTC daily |
| `0 10,15,20 * * *` | Three times daily |
| `0 12 * * *` | Once daily at noon UTC |

Start with twice daily. Instagram's algorithm rewards consistency over frequency.

---

## Token Refresh Process

None. `instagrapi` authenticates with username and password. There are no tokens to renew.

If Instagram flags a login from Render's IP as suspicious, log into the UNIT-7 account
once manually from a browser to clear the checkpoint, then trigger a new Render run.

---

## Ban Avoidance Summary

- Post maximum 3 times per day. Twice is safer.
- Never auto-follow, auto-like, or auto-comment in bulk.
- The Meta Graph API via a registered developer app is the official route — it is safe.
- Randomness in content type selection means no fixed pattern to flag.
- Keep the bio explicit: something like `fictional ai character / automated` covers the account under Instagram's parody and character account policy.
- Hashtags go in the first comment, not the caption. Looks cleaner and is standard practice.

---

## What Gets Better Over Time

At launch: UNIT-7 makes generic observations about whatever it sees.

After 50 posts: It has noted recurring patterns. Falls. Animals. Food crimes. It references them.

After 200 posts: The system prompt carries a dense worldview built from real posts the bot actually made. Captions feel less generated and more like a voice.

After 500 posts: Consider exporting the best-performing captions (high saves and shares) and fine-tuning `gpt-4o-mini` on them. This locks in the specific voice that worked rather than a prompted approximation of it. Fine-tuning 200 examples costs roughly 3-8 USD on OpenAI's platform and makes inference cheaper too.

The account is designed to be more interesting in month 6 than it is on day 1.
That is the whole point.

---

*End of build spec. Feed this document to Claude Code and build section by section.*
*Start with credentials, then get the script running locally, then deploy.*
