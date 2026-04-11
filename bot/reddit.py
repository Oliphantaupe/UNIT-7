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

# Subreddits known to produce video content — searched first on video_only runs
VIDEO_SUBREDDITS = [
    'shitposting', 'okbuddyretard', 'cursedmemes', 'hmmm',
    'surrealmemes', 'nukedmemes', 'deepfriedmemes', 'oddlyterrifying',
    'analog_horror', 'backrooms', 'thomasthetankengine', 'imsorryjon',
    'meirl', 'me_irl', 'SCP',
]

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


def _is_valid_post(data, seen_ids, video_only=False, image_only=False):
    if data['id'] in seen_ids:
        return False
    if data.get('over_18'):
        return False
    if data.get('score', 0) <= 100:
        return False
    if _is_meta_post(data.get('title', '')):
        return False
    hint = data.get('post_hint', '')
    if hint == 'hosted:video' and data.get('is_video'):
        if image_only:
            return False
        return bool(
            data.get('media', {}).get('reddit_video', {}).get('fallback_url')
        )
    if video_only:
        return False
    if hint == 'image':
        url = data.get('url', '')
        return (
            url.endswith(('.jpg', '.jpeg', '.png'))
            and not any(domain in url for domain in BLOCKED_DOMAINS)
        )
    return False


def get_meme(seen_ids, subreddit, known_entity_names=None, video_only=False, image_only=False):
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
    valid = [p['data'] for p in posts if _is_valid_post(p['data'], seen_ids, video_only=video_only, image_only=image_only)]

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


def find_meme(seen_ids, known_entity_names=None, video_only=False, image_only=False):
    if video_only:
        # Video-priority order: known video subs first, then the rest
        remaining = [s for s in (SUBREDDITS_BROAD + SUBREDDITS_NICHE)
                     if s not in VIDEO_SUBREDDITS]
        shuffled = random.sample(VIDEO_SUBREDDITS, len(VIDEO_SUBREDDITS)) + \
                   random.sample(remaining, len(remaining))
    else:
        # Standard weighted shuffle
        weighted = (SUBREDDITS_BROAD * SUBREDDITS_BROAD_WEIGHT
                    + SUBREDDITS_NICHE * SUBREDDITS_NICHE_WEIGHT)
        shuffled = random.sample(weighted, len(weighted))

    seen_subs = set()
    for attempt, subreddit in enumerate(shuffled, 1):
        if subreddit in seen_subs:
            continue
        seen_subs.add(subreddit)
        print(f"attempt {attempt}...")
        post = get_meme(seen_ids, subreddit, known_entity_names=known_entity_names,
                        video_only=video_only, image_only=image_only)
        if post:
            return post, subreddit
    return None, None


def download_image(url):
    r = requests.get(url, headers={'User-Agent': 'unit7bot/0.2'}, timeout=15)
    r.raise_for_status()
    raw_ext = url.split('.')[-1].split('?')[0]
    ext = raw_ext if raw_ext in ('jpg', 'jpeg', 'png', 'gif', 'webp') else 'jpg'
    path = os.path.join(tempfile.gettempdir(), f'reddit_image.{ext}')
    with open(path, 'wb') as f:
        f.write(r.content)
    return path


def download_video(post):
    """
    Download a Reddit-hosted video post using yt-dlp, then re-encode to
    h264/aac mp4 so moviepy can reliably read it regardless of source codec.
    Returns path to final MP4.
    """
    import subprocess
    import yt_dlp
    post_url = f"https://www.reddit.com{post['permalink']}"
    tmp = tempfile.gettempdir()
    raw_path = os.path.join(tmp, 'reddit_video_raw.mp4')
    final_path = os.path.join(tmp, 'reddit_video.mp4')

    for p in (raw_path, final_path):
        if os.path.exists(p):
            os.remove(p)

    ydl_opts = {
        'format': 'bestvideo+bestaudio/best',
        'outtmpl': raw_path,
        'quiet': True,
        'no_warnings': True,
        'merge_output_format': 'mp4',
    }
    with yt_dlp.YoutubeDL(ydl_opts) as ydl:
        ydl.download([post_url])

    if not os.path.exists(raw_path) or os.path.getsize(raw_path) < 10_000:
        raise RuntimeError(f"yt-dlp produced no usable output for {post_url}")

    # Re-encode to h264/aac so moviepy always gets a compatible file
    result = subprocess.run(
        ['ffmpeg', '-y', '-i', raw_path,
         '-c:v', 'libx264', '-preset', 'ultrafast', '-crf', '23',
         '-c:a', 'aac', '-b:a', '128k',
         final_path],
        capture_output=True, timeout=120
    )
    if result.returncode != 0 or not os.path.exists(final_path):
        raise RuntimeError(f"ffmpeg re-encode failed: {result.stderr.decode()[:200]}")

    return final_path
