"""
Kafka Reddit producer — Stage 3 (due May 24).

Polls all 15 subreddits every 60 seconds and publishes new posts to the
`reddit_posts` Kafka topic. Tracks seen IDs in memory to avoid duplicates.

Run with Docker Kafka (see docker-compose.yml in this directory):
    docker-compose up -d
    python analytics/streaming/producer.py

Each message is a JSON object with the fields the bot needs to score + use.
"""
import json
import os
import time
from datetime import datetime, timezone

import requests
from kafka import KafkaProducer

KAFKA_BOOTSTRAP = os.environ.get('KAFKA_BOOTSTRAP', 'localhost:9092')
TOPIC = 'reddit_posts'
POLL_INTERVAL = 60  # seconds

SUBREDDITS = [
    'okbuddyretard', 'shitposting', 'imsorryjon', 'cursedmemes', 'hmmm',
    'surrealmemes', 'deepfriedmemes', 'sbubby', 'nukedmemes', 'angryupvote',
    'meirl', 'me_irl', 'terriblefacebookmemes', 'liminalspace', 'liminalspaces',
]

BLOCKED_DOMAINS = {
    'alamy.com', 'gettyimages.com', 'shutterstock.com', 'istockphoto.com', 'dreamstime.com'
}

HEADERS = {'User-Agent': 'UNIT-7 kafka-producer/1.0'}


def fetch_subreddit(subreddit: str, limit: int = 25) -> list[dict]:
    url = f'https://www.reddit.com/r/{subreddit}/hot.json?limit={limit}'
    try:
        resp = requests.get(url, headers=HEADERS, timeout=10)
        resp.raise_for_status()
    except Exception as e:
        print(f"  [{subreddit}] fetch error: {e}")
        return []

    posts = []
    now = datetime.now(timezone.utc).timestamp()
    for item in resp.json().get('data', {}).get('children', []):
        p = item.get('data', {})
        if not p.get('url'):
            continue
        if any(d in p.get('url', '') for d in BLOCKED_DOMAINS):
            continue
        if p.get('post_hint') not in ('image', 'hosted:video'):
            continue
        age_hours = (now - p.get('created_utc', now)) / 3600
        upvotes = p.get('ups', 0)
        comments = p.get('num_comments', 0)
        score = upvotes + (comments * 2) - (age_hours * 5)
        posts.append({
            'id': p['id'],
            'subreddit': subreddit,
            'title': p.get('title', ''),
            'url': p['url'],
            'upvotes': upvotes,
            'comments': comments,
            'age_hours': round(age_hours, 2),
            'score': round(score, 2),
            'post_hint': p.get('post_hint', ''),
            'fetched_at': datetime.utcnow().isoformat(),
        })
    return posts


def run():
    producer = KafkaProducer(
        bootstrap_servers=KAFKA_BOOTSTRAP,
        value_serializer=lambda v: json.dumps(v).encode('utf-8'),
        key_serializer=lambda k: k.encode('utf-8'),
    )
    print(f"Producer connected to {KAFKA_BOOTSTRAP}, topic: {TOPIC}")
    seen_ids: set[str] = set()

    while True:
        published = 0
        for sub in SUBREDDITS:
            posts = fetch_subreddit(sub)
            for post in posts:
                if post['id'] in seen_ids:
                    continue
                seen_ids.add(post['id'])
                producer.send(TOPIC, key=post['id'], value=post)
                published += 1
            time.sleep(0.2)  # gentle per-subreddit pacing

        producer.flush()
        print(f"[{datetime.utcnow().strftime('%H:%M:%S')}] published {published} new posts | seen: {len(seen_ids)}")
        time.sleep(POLL_INTERVAL)


if __name__ == '__main__':
    run()
