import os
import random
import tempfile
import requests

SUBREDDITS = [
    'okbuddyretard', 'shitposting', 'imsorryjon',
    'cursedmemes', 'hmmm', 'surrealmemes',
    'deepfriedmemes', 'sbubby', 'nukedmemes',
    'angryupvote', 'meirl', 'me_irl',
    'terriblefacebookmemes', 'liminalspace', 'liminalspaces',
]

BLOCKED_DOMAINS = [
    'alamy.com', 'gettyimages.com', 'shutterstock.com',
    'istockphoto.com', 'dreamstime.com', 'stockphoto.com',
]

DECAY_PENALTY = 5  # score points lost per hour of age


def _score(post):
    upvotes = post.get('score', 0)
    comments = post.get('num_comments', 0)
    age_hours = max(1, (post.get('created_utc', 0)))
    # age_hours calculated from epoch — approximate relative decay
    import time
    age_hours = max(1, (time.time() - post.get('created_utc', time.time())) / 3600)
    return upvotes + (comments * 2) - (age_hours * DECAY_PENALTY)


def get_meme(seen_ids, subreddit):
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
    ]

    print(f"  {len(valid)} valid posts found")
    if not valid:
        return None

    # Score and pick weighted-random from top 5
    scored = sorted(valid, key=_score, reverse=True)
    top5 = scored[:5]
    weights = [max(1, _score(p)) for p in top5]
    pick = random.choices(top5, weights=weights, k=1)[0]
    print(f"  selected: \"{pick['title']}\" (score: {pick['score']})")
    return pick


def find_meme(seen_ids):
    shuffled = random.sample(SUBREDDITS, len(SUBREDDITS))
    for attempt, subreddit in enumerate(shuffled, 1):
        print(f"attempt {attempt}/{len(SUBREDDITS)}...")
        post = get_meme(seen_ids, subreddit)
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
