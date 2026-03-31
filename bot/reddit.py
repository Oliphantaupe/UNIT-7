import os
import random
import tempfile
import time
import requests

# ── Subreddit tiers ────────────────────────────────────────────────────────────
# BROAD: broadly recognizable content, general internet audience gets it
# NICHE: requires fandom/subculture knowledge — flavor, not the main feed

SUBREDDITS_BROAD = [
    'okbuddyretard', 'shitposting', 'cursedmemes', 'hmmm',
    'surrealmemes', 'deepfriedmemes', 'nukedmemes', 'angryupvote',
    'meirl', 'me_irl', 'terriblefacebookmemes', 'imsorryjon',
    'sbubby', 'cursedcomments', 'CrappyDesign', 'forbiddensnacks',
    'oddlyterrifying', 'OSHA',
]

SUBREDDITS_NICHE = [
    'liminalspace', 'liminalspaces', 'deadmalls', 'weirdcore',
    'backrooms', 'analog_horror', 'SCP', 'cursedcomics',
    'thomasthetankengine', '19684',
]

# Broad subs picked ~75% of the time, niche ~25%
SUBREDDITS_BROAD_WEIGHT = 3
SUBREDDITS_NICHE_WEIGHT = 1

BLOCKED_DOMAINS = [
    'alamy.com', 'gettyimages.com', 'shutterstock.com',
    'istockphoto.com', 'dreamstime.com', 'stockphoto.com',
]

DECAY_PENALTY = 5  # score points lost per hour of age


def _score(post):
    upvotes = post.get('score', 0)
    comments = post.get('num_comments', 0)
    age_hours = max(1, (time.time() - post.get('created_utc', time.time())) / 3600)
    return upvotes + (comments * 2) - (age_hours * DECAY_PENALTY)


def _is_meta_post(title):
    """Filter posts that are about Reddit/subreddit culture rather than standalone content."""
    title_lower = title.lower()
    # Posts referencing subreddits by name are meta-commentary only Redditors understand
    if 'r/' in title_lower:
        return True
    return False


def get_meme(seen_ids, subreddit, known_entity_names=None):
    print(f"  browsing r/{subreddit}...")
    try:
        r = requests.get(
            f'https://www.reddit.com/r/{subreddit}/hot.json?limit=50',
            headers={'User-Agent': 'unit7bot/0.2'},
            timeout=10
        )
        r.raise_for_status()
    except Exception as e:
        print(f"  r/{subreddit} fetch failed: {e}")
        return None

    posts = r.json()['data']['children']

    valid = [
        p['data'] for p in posts
        if p['data'].get('post_hint') == 'image'
        and p['data']['score'] > 100
        and not p['data']['over_18']
        and p['data']['id'] not in seen_ids
        and p['data']['url'].endswith(('.jpg', '.jpeg', '.png'))
        and not any(domain in p['data']['url'] for domain in BLOCKED_DOMAINS)
        and not _is_meta_post(p['data']['title'])
    ]

    print(f"  {len(valid)} valid posts found")
    if not valid:
        return None

    # Base score
    def post_score(p):
        s = _score(p)
        # Entity recognition boost: +15% per known entity found in the title
        if known_entity_names:
            padded = f' {p["title"].lower()} '
            hits = sum(1 for name in known_entity_names if f' {name} ' in padded)
            s *= (1 + hits * 0.15)
        return s

    scored = sorted(valid, key=post_score, reverse=True)
    top5 = scored[:5]
    weights = [max(1, post_score(p)) for p in top5]
    pick = random.choices(top5, weights=weights, k=1)[0]
    print(f"  selected: \"{pick['title']}\" (score: {pick['score']})")
    return pick


def find_meme(seen_ids, known_entity_names=None):
    # Build weighted subreddit list: broad subs appear 3x, niche 1x
    weighted = (SUBREDDITS_BROAD * SUBREDDITS_BROAD_WEIGHT
                + SUBREDDITS_NICHE * SUBREDDITS_NICHE_WEIGHT)
    shuffled = random.sample(weighted, len(weighted))

    seen_subs = set()
    for attempt, subreddit in enumerate(shuffled, 1):
        if subreddit in seen_subs:
            continue
        seen_subs.add(subreddit)
        print(f"attempt {attempt}...")
        post = get_meme(seen_ids, subreddit, known_entity_names=known_entity_names)
        if post:
            return post, subreddit
    return None, None


def download_image(url):
    r = requests.get(url, headers={'User-Agent': 'unit7bot/0.2'}, timeout=15)
    r.raise_for_status()
    ext = url.split('.')[-1].split('?')[0]
    path = os.path.join(tempfile.gettempdir(), f'reddit_image.{ext}')
    with open(path, 'wb') as f:
        f.write(r.content)
    return path
