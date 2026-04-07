"""
queue.py — add a video to UNIT-7's repost queue.

Usage:
    python queue.py <instagram_url_or_mp4_path>
    python queue.py https://www.instagram.com/reel/xyz123/
    python queue.py /path/to/video.mp4

The next bot run will post this before picking anything from Reddit.
"""
import os
import sys
from dotenv import load_dotenv
load_dotenv()

import bot.db as db


def main():
    if len(sys.argv) < 2:
        print("usage: python queue.py <url_or_file_path>")
        sys.exit(1)

    source = sys.argv[1].strip()
    db.init_db()

    if os.path.isfile(source):
        source_type = 'file'
    else:
        source_type = 'url'

    db.queue_add(source, source_type=source_type)
    print(f"added to queue ({source_type}): {source}")

    # Show current queue
    import sqlite3
    conn = sqlite3.connect(db.DB_PATH)
    conn.row_factory = sqlite3.Row
    pending = conn.execute(
        "SELECT id, source, source_type, added_at FROM repost_queue WHERE status = 'pending' ORDER BY added_at ASC"
    ).fetchall()
    conn.close()
    print(f"\nqueue ({len(pending)} pending):")
    for item in pending:
        print(f"  [{item['id']}] {item['source_type']} — {item['source']}")


if __name__ == '__main__':
    main()
