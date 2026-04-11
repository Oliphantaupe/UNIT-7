import os
import re
import random
import subprocess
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
    Download a Reddit-hosted video post. Returns path to merged MP4.
    DASH streams: video-only at fallback_url, audio at same base /DASH_audio.mp4.
    Falls back to video-only if audio stream is unavailable or ffmpeg is missing.
    """
    fallback_url = post['media']['reddit_video']['fallback_url']
    # Base: https://v.redd.it/{id}/
    match = re.match(r'(https://v\.redd\.it/[^/]+/)', fallback_url)
    if not match:
        raise ValueError(f"Cannot parse Reddit video base URL: {fallback_url}")
    base = match.group(1)

    headers = {'User-Agent': 'unit7bot/0.2'}
    tmp = tempfile.gettempdir()
    video_path = os.path.join(tmp, 'reddit_video_raw.mp4')
    audio_path = os.path.join(tmp, 'reddit_audio_raw.mp4')
    merged_path = os.path.join(tmp, 'reddit_video_merged.mp4')

    # Download video stream
    r = requests.get(base + 'DASH_720.mp4', headers=headers, timeout=60)
    if not r.ok:
        r = requests.get(base + 'DASH_480.mp4', headers=headers, timeout=60)
    r.raise_for_status()
    with open(video_path, 'wb') as f:
        f.write(r.content)

    # Download audio stream (may not exist for silent videos)
    has_audio = False
    try:
        ar = requests.get(base + 'DASH_audio.mp4', headers=headers, timeout=15)
        if ar.ok:
            with open(audio_path, 'wb') as f:
                f.write(ar.content)
            has_audio = True
    except Exception:
        pass

    # Merge with ffmpeg if audio is available
    if has_audio:
        try:
            result = subprocess.run(
                ['ffmpeg', '-y', '-i', video_path, '-i', audio_path,
                 '-c:v', 'copy', '-c:a', 'aac', '-shortest', merged_path],
                capture_output=True, timeout=60
            )
            if result.returncode == 0:
                return merged_path
        except Exception as e:
            print(f"  ffmpeg merge failed: {e}")

    return video_path
