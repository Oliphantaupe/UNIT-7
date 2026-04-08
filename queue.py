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
    db.init_db()

    if len(sys.argv) < 2:
        # No args — just show current queue
        import sqlite3
        conn = sqlite3.connect(db.DB_PATH)
        conn.row_factory = sqlite3.Row
        pending = conn.execute(
            "SELECT id, source, source_type, added_at FROM repost_queue WHERE status = 'pending' ORDER BY added_at ASC"
        ).fetchall()
        conn.close()
        if not pending:
            print("queue is empty")
        else:
            print(f"queue ({len(pending)} pending):")
            for item in pending:
                print(f"  [{item['id']}] {item['source_type']} — {item['source']}")
        return

    source = sys.argv[1].strip()


    if os.path.isfile(source):
        source_type = 'file'
    else:
        source_type = 'url'

    db.queue_add(source, source_type=source_type)
    print(f"added to queue ({source_type}): {source}")
    print("run 'python main.py' to post it, or wait for the next scheduled run.")


if __name__ == '__main__':
    main()
