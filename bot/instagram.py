import os
import random
import tempfile
from pathlib import Path

import moviepy.editor as mp
from instagrapi import Client


def _patch_instagrapi():
    """
    Monkey-patch instagrapi's search_music to skip null track items in the API
    response instead of crashing on .get(). Applied at import time — no separate
    patch script needed, survives reinstalls.
    """
    try:
        import instagrapi.mixins.fbsearch as fb
        from instagrapi.extractors import extract_track

        def _search_music(self, query: str):
            params = {"query": query, "type": "music"}
            result = self.private_request("music/audio_global_search/", params=params)
            return [
                extract_track(item["track"])
                for item in result.get("items", [])
                if item.get("track")
            ]

        fb.FbSearchMixin.search_music = _search_music
    except Exception:
        pass


_patch_instagrapi()

IG_USERNAME = os.environ['IG_USERNAME']
IG_PASSWORD = os.environ['IG_PASSWORD']
SESSION_FILE = os.environ.get('IG_SESSION_FILE', 'credentials/instagram_session.json')

MUSIC_QUERIES = {
    'cursed_image': ['phonk', 'dark trap', 'drill', 'rage'],
    'thought_card':  ['phonk', 'dark trap', 'drill', 'rage'],
    'system_log':    ['phonk', 'dark trap', 'drill', 'rage'],
}

HASHTAG_FALLBACKS = {
    'cursed_image': '#memes #funny #humor #reels #viral #trending #lol #comedy #unit7 #cursedmemes #aihumor #absurdmemes #darkhumor #shitposting #hmmm #cursed #surrealmemes #weirdmemes #cursedimages #oddlyterrifying',
    'thought_card': '#memes #funny #humor #reels #viral #trending #lol #comedy #unit7 #cursedmemes #aihumor #absurdmemes #darkhumor #shitposting #robotthoughts #aiobservations #existentialcrisis #deepthoughts #philosophy #relatable',
    'system_log':   '#memes #funny #humor #reels #viral #trending #lol #comedy #unit7 #cursedmemes #aihumor #absurdmemes #darkhumor #shitposting #glitch #systemerror #terminal #voidcore #tech #matrix',
}


def get_client():
    cl = Client()
    if os.path.exists(SESSION_FILE):
        print("  loading saved instagram session...")
        cl.load_settings(SESSION_FILE)
        cl.login(IG_USERNAME, IG_PASSWORD)
    else:
        print("  no session found, logging in fresh...")
        cl.login(IG_USERNAME, IG_PASSWORD)
        cl.dump_settings(SESSION_FILE)
        print(f"  session saved to {SESSION_FILE}")
    return cl


def get_music_track(cl, content_type):
    queries = MUSIC_QUERIES.get(content_type, ['ambient'])
    random.shuffle(queries)
    for query in queries:
        try:
            print(f"  searching music: '{query}'...")
            tracks = cl.search_music(query)
            if tracks:
                track = random.choice(tracks[:5])
                print(f"  track: {track.title} — {track.display_artist}")
                return track
        except Exception as e:
            print(f"  '{query}' failed: {e}")
    print("  no music found")
    return None


def post_reel(cl, video_path, caption, content_type='cursed_image', thumbnail_path=None, skip_music=False):
    if skip_music:
        print("  posting video with original audio (no music overlay)...")
        kwargs = {}
        if thumbnail_path:
            kwargs['thumbnail'] = Path(thumbnail_path)
        return cl.clip_upload(Path(video_path), caption, **kwargs)

    track = get_music_track(cl, content_type)

    if track:
        # Bake audio ourselves + upload via clip_upload (not clip_upload_as_reel_with_music)
        # clip_upload accepts music metadata; clip_upload_as_reel_with_music 500s on configure_to_clips
        try:
            print("  downloading track audio...")
            tmp_audio_dir = Path(tempfile.gettempdir())
            audio_path = cl.track_download_by_url(track.uri, 'unit7_track', tmp_audio_dir)

            print("  baking audio into reel...")
            highlight_ms = track.highlight_start_times_in_ms[0] if track.highlight_start_times_in_ms else 0
            start_s = highlight_ms / 1000

            video = mp.VideoFileClip(str(video_path))
            duration_ms = int(video.duration * 1000)
            audio = mp.AudioFileClip(str(audio_path)).subclip(start_s, start_s + video.duration)
            merged = video.set_audio(audio)
            merged_path = Path(tempfile.gettempdir()) / 'reel_with_audio.mp4'
            merged.write_videofile(str(merged_path), logger=None, codec='libx264', audio_codec='aac')
            video.close()
            audio.close()

            extra_data = {
                "clips_audio_metadata": {
                    "original": {"volume_level": 0.0},
                    "song": {
                        "volume_level": 1.0,
                        "is_saved": "0",
                        "artist_name": track.display_artist,
                        "audio_asset_id": track.id,
                        "audio_cluster_id": track.audio_cluster_id,
                        "track_name": track.title,
                        "is_picked_precapture": "1",
                    },
                },
                "music_params": {
                    "audio_asset_id": track.id,
                    "audio_cluster_id": track.audio_cluster_id,
                    "audio_asset_start_time_in_ms": highlight_ms,
                    "derived_content_start_time_in_ms": 0,
                    "overlap_duration_in_ms": duration_ms,
                    "product": "story_camera_clips_v2",
                    "song_name": track.title,
                    "artist_name": track.display_artist,
                    "alacorn_session_id": "null",
                },
            }
            kwargs = {'extra_data': extra_data}
            if thumbnail_path:
                kwargs['thumbnail'] = Path(thumbnail_path)
            media = cl.clip_upload(merged_path, caption, **kwargs)
            print("  posted with baked audio")
            return media
        except Exception as e:
            print(f"  audio bake failed: {e}")
            if hasattr(cl, 'last_json'):
                print(f"  instagram response: {cl.last_json}")

    # Fallback: silent reel
    print("  posting without music...")
    kwargs = {}
    if thumbnail_path:
        kwargs['thumbnail'] = Path(thumbnail_path)
    return cl.clip_upload(Path(video_path), caption, **kwargs)


def download_from_url(url):
    """
    Download a video from a URL (Instagram, YouTube, etc.) using yt-dlp.
    Returns path to downloaded MP4.
    """
    import yt_dlp
    out_path = os.path.join(tempfile.gettempdir(), 'queued_video.mp4')
    if os.path.exists(out_path):
        os.remove(out_path)
    ydl_opts = {
        'format': 'bestvideo[ext=mp4]+bestaudio[ext=m4a]/best[ext=mp4]/best',
        'outtmpl': out_path,
        'quiet': True,
        'no_warnings': True,
        'merge_output_format': 'mp4',
    }
    with yt_dlp.YoutubeDL(ydl_opts) as ydl:
        ydl.download([url])
    return out_path


def fetch_comments(cl, media_id, amount=20):
    try:
        return cl.media_comments(media_id, amount=amount)
    except Exception as e:
        print(f"  could not fetch comments for {media_id}: {e}")
        return []


def fetch_child_comments(cl, media_id, comment_pk):
    """Fetch all child comments (thread replies) for a given parent comment."""
    try:
        result = cl.private_request(
            f"media/{cl.media_id(media_id)}/comments/{comment_pk}/child_comments/"
        )
        from instagrapi.extractors import extract_comment
        return [extract_comment(c) for c in result.get("child_comments", [])]
    except Exception as e:
        print(f"  could not fetch child comments for {comment_pk}: {e}")
        return []


def reply_to_comment(cl, media_id, comment_id, reply_text):
    cl.media_comment(media_id, reply_text, replied_to_comment_id=comment_id)


def post_hashtag_comment(cl, media_id, hashtags):
    """Post hashtags as first comment. `hashtags` is a pre-generated string."""
    cl.media_comment(media_id, hashtags)
