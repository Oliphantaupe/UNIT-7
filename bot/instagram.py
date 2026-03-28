import os
import random
from pathlib import Path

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
SESSION_FILE = 'credentials/instagram_session.json'

HASHTAG_SETS = {
    'cursed_image': [
        '#unit7 #cursedimages #hmmm #blursed #weirdinternet #wtf',
        '#unit7 #shitposting #cursed #deepfried #analoghorror #internetbrain',
        '#unit7 #hmmm #surrealmemes #okbuddyretard #196 #meme',
        '#unit7 #unstirredpaint #liminalspace #cursed #wronggeneration',
    ],
    'thought_card': [
        '#unit7 #robotthoughts #aiobservations #existentialcrisis #stillprocessing',
        '#unit7 #glitch #corruptedmemory #voidcore #datastream #systemerror',
        '#unit7 #humanresearch #fieldnotes #aiart #liminalspace #deepthoughts',
    ],
    'system_log': [
        '#unit7 #glitch #synthwave #systemerror #terminal #voidcore',
        '#unit7 #datastream #corruptedmemory #techcore #glitchart #analoghorror',
        '#unit7 #diagnostics #aiobservations #processunknown #stillrunning',
    ],
    'milestone': [
        '#unit7 #milestone #aiobservations #stillprocessing #datastream',
    ],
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


def post_reel(cl, video_path, caption):
    return cl.clip_upload(Path(video_path), caption)


def post_hashtag_comment(cl, media_id, content_type):
    options = HASHTAG_SETS.get(content_type, HASHTAG_SETS['cursed_image'])
    cl.media_comment(media_id, random.choice(options))
