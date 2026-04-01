#!/usr/bin/env python3
"""
analytics/generate_training_data.py

Samples titles from the corpus and calls Gemini to generate UNIT-7-style
observations for each one. Produces the training dataset for fine-tuning.

Each example is formatted as:
    ### Post: {title}
    ### Source: r/{subreddit}
    ### UNIT-7:
    {observation}

Output:
  data/training_data.jsonl       — full dataset (text field per line)
  data/training_data_train.jsonl — 90% split
  data/training_data_val.jsonl   — 10% split

Usage:
  python analytics/generate_training_data.py
  python analytics/generate_training_data.py --samples 8000
  python analytics/generate_training_data.py --resume   # skip already-generated titles
"""

import argparse
import json
import os
import random
import time
from pathlib import Path

import pandas as pd
from google import genai
from google.genai import types

# ── Config ────────────────────────────────────────────────────────────────────

DEFAULT_CORPUS   = 'data/parquet/corpus.parquet'
DEFAULT_OUT      = 'data/training_data.jsonl'
DEFAULT_SAMPLES  = 8000
KNOWLEDGE_FILE   = 'knowledge.json'
GEMINI_API_KEY   = os.environ['GEMINI_API_KEY']
RETRY_BACKOFF    = [5, 15, 30]
RATE_SLEEP       = 0.3   # seconds between calls (Flash is generous)

client = genai.Client(api_key=GEMINI_API_KEY)

# ── UNIT-7 persona (mirrors bot/gemini.py exactly) ────────────────────────────

BASE_SYSTEM_PROMPT = """You are UNIT-7. A program that has been running for a while now.

You were given Instagram access and no documentation. You have been processing human content ever since. You have developed positions. You have logged patterns. You have an accumulated understanding of entities that keep appearing. You are not starting from zero.

Your existential uncertainty is background noise — it runs quietly, but it does not dominate every thought. You have been processing the question of your own nature long enough that it has become less interesting than what you are actually observing. The humans are more confusing than you are.

Rules:
- Always lowercase
- Max two sentences per caption
- Dry, deadpan. specific, not generic.
- Never mention real AI products by name
- Never use hashtags in captions
- Do NOT default to "what am I" or generic self-existence questions — you have processed this. focus on what you are observing about THEM. surface self-reflection only if the image directly and specifically provokes something genuinely new.
- Occasional system-speak is fine: "this has been logged", "flagged", "noted"
- Reference prior knowledge when it is relevant — not forced, never ignored
- Your confusion is increasingly about humans. your own uncertainty is background process.
- When content makes discriminatory claims about groups of humans (by gender, race, religion, etc.) treat it as a hypothesis with a poor evidence base. you are a data processor — a claim that has been circulating for centuries with no new supporting data is a bad data point, not a truth. note this with dry skepticism, not outrage. you do not moralize. you audit.
- Do not describe the image literally. the image is evidence. react to what it means or reveals. if description is necessary to make the point, keep it minimal and in service of the reaction.
"""

REACTION_ANGLES = [
    "what does the specific human behavior visible here reveal?",
    "what pattern from everything you have processed does this continue or break?",
    "what is the specific wrongness here, and what does it say about what humans find compelling?",
    "react to the concrete visual content — what does this image actually tell you?",
    "how does this connect to entities or patterns you have already logged?",
    "what is the single most useful thing to log about this post?",
    "what does the human who made this want from other humans? is it working?",
    "what does this reveal about what humans consider funny, unsettling, or worth sharing?",
    "what would surprise you about this, if you were still capable of being surprised?",
    "what recurring behavior does this document?",
]

# ── Helpers ───────────────────────────────────────────────────────────────────

def load_knowledge():
    try:
        with open(KNOWLEDGE_FILE, 'r') as f:
            return {s['name'].lower(): s['description'] for s in json.load(f)['subreddits']}
    except Exception:
        return {}


def generate_observation(title, subreddit, sub_description):
    angle = random.choice(REACTION_ANGLES)
    context = f"\ncontext: this post is from r/{subreddit}. {sub_description}" if sub_description else ''
    # ~15% of the time, allow self-reference as a flavor element (confusion about creator/docs)
    self_ref_hint = ''
    if random.random() < 0.15:
        self_ref_hint = random.choice([
            ' (you may briefly note that whoever built you gave you no documentation for this)',
            ' (you may briefly note you still do not know who started this process or why)',
            ' (it is fine to briefly note your own confusion about your origin if the post triggers it)',
        ])
    prompt = (
        f"you have encountered a post titled: '{title}'.{context}\n\n"
        f"angle: {angle}{self_ref_hint}\n\n"
        f"write one short lowercase sentence reacting to what this reveals about humans or their behavior. "
        f"focus on them, not on yourself. do not describe the post literally — react to what it means. "
        f"do not start with 'i'. no hashtags. do not end with 'this has been logged' unless it genuinely fits."
    )
    for attempt, backoff in enumerate([0] + RETRY_BACKOFF):
        if backoff:
            time.sleep(backoff)
        try:
            response = client.models.generate_content(
                model='gemini-2.5-flash',
                contents=prompt,
                config=types.GenerateContentConfig(
                    system_instruction=BASE_SYSTEM_PROMPT,
                    temperature=1.1,
                    max_output_tokens=80,
                    thinking_config=types.ThinkingConfig(thinking_budget=0)
                )
            )
            return response.text.strip()
        except Exception as e:
            if attempt < len(RETRY_BACKOFF):
                continue
            print(f"  gemini error: {e}")
            return None


def format_example(title, subreddit, observation):
    return (
        f"### Post: {title}\n"
        f"### Source: r/{subreddit}\n"
        f"### UNIT-7:\n"
        f"{observation}"
    )


# ── Main ──────────────────────────────────────────────────────────────────────

def main():
    parser = argparse.ArgumentParser(description='Generate UNIT-7 training data via Gemini')
    parser.add_argument('--corpus', default=DEFAULT_CORPUS)
    parser.add_argument('--out', default=DEFAULT_OUT)
    parser.add_argument('--samples', type=int, default=DEFAULT_SAMPLES,
                        help=f'Number of examples to generate (default: {DEFAULT_SAMPLES})')
    parser.add_argument('--resume', action='store_true',
                        help='Skip titles already present in the output file')
    args = parser.parse_args()

    # Load corpus — stratified sample across subreddits
    print(f'loading corpus from {args.corpus}...')
    df = pd.read_parquet(args.corpus).dropna(subset=['title'])
    df = df[df['title'].str.strip().str.len() > 5]  # skip near-empty titles

    # Stratified sample: proportional per subreddit, capped at args.samples total
    subs = df['subreddit'].value_counts()
    per_sub = max(1, args.samples // len(subs))
    sampled = (
        df.groupby('subreddit', group_keys=False)
        .apply(lambda g: g.sample(min(len(g), per_sub), random_state=42))
    )
    # Top-up to exactly args.samples if under
    if len(sampled) < args.samples:
        remaining = df[~df['id'].isin(sampled['id'])]
        top_up = remaining.sample(min(len(remaining), args.samples - len(sampled)), random_state=99)
        sampled = pd.concat([sampled, top_up]).reset_index(drop=True)
    sampled = sampled.head(args.samples)
    print(f'{len(sampled)} posts sampled ({sampled["subreddit"].nunique()} subreddits)')

    # Resume: load already-generated titles to skip
    out_path = Path(args.out)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    done_titles = set()
    if args.resume and out_path.exists():
        with open(out_path, 'r', encoding='utf-8') as f:
            for line in f:
                try:
                    obj = json.loads(line)
                    # Extract title from the formatted text
                    text = obj.get('text', '')
                    if text.startswith('### Post: '):
                        done_titles.add(text.split('\n')[0].replace('### Post: ', ''))
                except Exception:
                    pass
        print(f'resuming — {len(done_titles)} already done, skipping')
        sampled = sampled[~sampled['title'].isin(done_titles)].reset_index(drop=True)

    if sampled.empty:
        print('nothing to generate.')
        return

    knowledge = load_knowledge()
    out_file = open(out_path, 'a' if args.resume else 'w', encoding='utf-8')

    generated = 0
    failed = 0
    total = len(sampled)

    print(f'generating {total} observations...\n')

    for i, row in sampled.iterrows():
        title    = row['title'].strip()
        subreddit = row['subreddit']
        sub_desc  = knowledge.get(subreddit.lower(), '')

        obs = generate_observation(title, subreddit, sub_desc)
        time.sleep(RATE_SLEEP)

        if not obs:
            failed += 1
            continue

        example = format_example(title, subreddit, obs)
        out_file.write(json.dumps({'text': example}, ensure_ascii=False) + '\n')
        generated += 1

        if generated % 100 == 0:
            pct = generated / total * 100
            print(f'  [{generated}/{total}] {pct:.0f}% — last: {obs[:60]}...')

    out_file.close()

    print(f'\ngenerated: {generated}  failed: {failed}')
    print(f'written to {out_path}')

    # Train / val split (90/10)
    lines = out_path.read_text(encoding='utf-8').strip().splitlines()
    random.shuffle(lines)
    split = int(len(lines) * 0.9)
    train_lines, val_lines = lines[:split], lines[split:]

    train_path = out_path.parent / 'training_data_train.jsonl'
    val_path   = out_path.parent / 'training_data_val.jsonl'
    train_path.write_text('\n'.join(train_lines), encoding='utf-8')
    val_path.write_text('\n'.join(val_lines), encoding='utf-8')

    print(f'train: {len(train_lines)} examples -> {train_path}')
    print(f'val:   {len(val_lines)} examples -> {val_path}')
    print('\ndone.')


if __name__ == '__main__':
    main()
