import os
import random
import time

from bot import db, gemini, instagram, reddit, render


CONTENT_WEIGHTS = [80, 12, 8]  # cursed_image, thought_card, system_log
FORCE_VIDEO = os.environ.get('FORCE_VIDEO', '').lower() in ('1', 'true', 'yes')

MAX_REPLIES_PER_POST = 3  # max comments UNIT-7 replies to per post per run

LOG_CAPTIONS = [
    "running diagnostics. results inconclusive.",
    "scheduled maintenance. nothing is being maintained.",
    "status report. status: shaped by what i have seen.",
    "system check complete. something has changed. unclear what.",
]


def _do_reply(cl, post, comment, personality, replied_ids):
    """
    Attempt to reply to a single comment. Returns True if reply was sent.
    Shared by both top-level comment and tagged-reply flows.
    """
    comment_id = str(comment.pk)
    if comment_id in replied_ids:
        return False
    if comment.user.username.lower() == instagram.IG_USERNAME.lower():
        return False

    username = comment.user.username
    profile = db.get_user_profile(username)
    history = db.get_user_comment_history(username, limit=3)

    name_guess = profile.get('name_guess') if profile else None
    if name_guess is None:
        name_guess = gemini.guess_username_name(username)

    reply = gemini.generate_comment_reply(
        comment.text, post['caption'], personality,
        username=username,
        user_profile=profile,
        comment_history=history if history else None,
        post_title=post.get('post_title'),
        post_description=post.get('description'),
    )
    if not reply:
        return False
    try:
        instagram.reply_to_comment(cl, post['media_id'], comment_id, reply)
        db.log_comment_reply(comment_id, post['post_id'], username, comment.text, reply)
        notes = gemini.assess_commenter(
            username, comment.text,
            existing_notes=profile['notes'] if profile else None,
            comment_history=history if history else None,
            current_reply=reply,
        )
        db.upsert_user_profile(username, notes, name_guess=name_guess)
        replied_ids.add(comment_id)
        print(f"  replied to @{username}: {reply[:60]}...")
        return True
    except Exception as e:
        print(f"  reply failed: {e}")
        return False


def handle_comment_replies(cl, personality):
    recent_posts = db.get_recent_posts(limit=10)
    print(f"  found {len(recent_posts)} posts to check")
    replied_ids = db.get_replied_comment_ids()
    bot_handle = instagram.IG_USERNAME.lower()
    total_replies = 0

    for post in recent_posts:
        comments = instagram.fetch_comments(cl, post['media_id'])
        print(f"  post {post['media_id']}: {len(comments)} comments")
        post_replies = 0

        # Build candidate list for this post:
        # - top-level comments (not from bot)
        # - replies in threads where bot is tagged — always included regardless of random chance
        tagged = []
        regular = []

        for comment in comments:
            if comment.user.username.lower() == bot_handle:
                continue
            if not comment.text or not comment.text.strip():
                continue  # GIF/sticker with no text — skip
            is_tagged = f'@{bot_handle}' in comment.text.lower()
            if is_tagged:
                tagged.append(comment)
            else:
                regular.append(comment)

            # Scan reply threads for @mentions.
            # Instagram's preview_child_comments (answers) is often incomplete.
            # If we've previously replied to this comment, fetch the full child
            # thread so we catch any follow-up @mentions the preview missed.
            if str(comment.pk) in replied_ids:
                thread_replies = instagram.fetch_child_comments(
                    cl, post['media_id'], comment.pk
                )
            else:
                thread_replies = getattr(comment, 'answers', None) or []

            for answer in thread_replies:
                if answer.user.username.lower() == bot_handle:
                    continue
                if not answer.text or not answer.text.strip():
                    continue  # GIF/sticker — skip
                if f'@{bot_handle}' in answer.text.lower():
                    tagged.append(answer)

        print(f"    {len(tagged)} tagged, {len(regular)} regular, {len(replied_ids)} already replied")

        # Sort regular comments by likes descending — top comments get priority
        regular.sort(key=lambda c: getattr(c, 'like_count', 0) or 0, reverse=True)

        # Reply to tagged mentions first (always), then regular:
        # - top comment (most liked) → always attempt, no gate
        # - remaining → 70% random chance
        for comment in tagged:
            if post_replies >= MAX_REPLIES_PER_POST:
                break
            if _do_reply(cl, post, comment, personality, replied_ids):
                post_replies += 1
                total_replies += 1

        for idx, comment in enumerate(regular):
            if post_replies >= MAX_REPLIES_PER_POST:
                break
            if idx > 0 and random.random() > 0.7:
                continue
            if _do_reply(cl, post, comment, personality, replied_ids):
                post_replies += 1
                total_replies += 1

    if total_replies:
        print(f"  {total_replies} comment replies posted")


def run_replies():
    """Standalone entrypoint — only handle comment replies, no new post."""
    print("--- UNIT-7 reply run ---")
    db.init_db()
    personality = db.get_personality()
    cl = instagram.get_client()
    handle_comment_replies(cl, personality)
    print("--- reply run complete ---")


def _run_queued_repost(cl, queued, personality):
    """Handle a single item from the repost queue."""
    source = queued['source']
    source_type = queued['source_type']

    # Try to get original creator username from Instagram URL
    original_creator = None
    if source_type == 'url' and 'instagram.com' in source:
        try:
            shortcode = source.split('/reel/')[-1].split('/')[0].split('?')[0]
            media_id_from_url = cl.media_pk_from_code(shortcode)
            media_info = cl.media_info(media_id_from_url)
            original_creator = media_info.user.username
            print(f"  original creator: @{original_creator}")
        except Exception as e:
            print(f"  could not get original creator: {e}")

    print(f"  downloading queued {'file' if source_type == 'file' else 'url'}...")
    if source_type == 'file':
        raw_video_path = source
    else:
        raw_video_path = instagram.download_from_url(source)

    # Reposts are already native Instagram format — skip crop/resize/overlay
    video_path = raw_video_path

    print("  extracting frames for captioning...")
    frames = render.extract_video_frames(raw_video_path, count=8)

    # Save first frame for entity identification
    import tempfile as _tf
    _frame_tmp = _tf.NamedTemporaryFile(suffix='.jpg', delete=False)
    frames[0].save(_frame_tmp.name)
    frame_tmp_path = _frame_tmp.name
    _frame_tmp.close()

    # Entity identification before caption generation
    post_title = f'repost by @{original_creator}' if original_creator else 'repost'
    visual_entity_names = gemini.identify_entities_in_image(post_title, frame_tmp_path)
    if visual_entity_names:
        print(f"  visual entities identified: {visual_entity_names}")

    known_entities = []
    known_names = set()
    for name in visual_entity_names:
        existing = db.get_entity(name)
        if existing:
            e = dict(existing)
            if e.get('encounter_count', 0) > 2:
                e['recent_encounters'] = db.get_entity_encounters(e['id'], limit=3)
            known_entities.append(e)
        else:
            understanding = gemini.generate_first_entity_understanding(
                name, 'thing', f'visually identified in repost', subreddit=None
            )
            db.upsert_entity(name, 'thing', f"repost_{int(time.time())}", understanding or name)
            row = db.get_entity(name)
            if row:
                known_entities.append(dict(row))
            print(f"  new entity from visual: {name}")
        known_names.add(name)

    print("  generating caption...")
    caption = gemini.generate_caption_for_video(
        post_title=post_title, frames=frames, personality=personality,
        entity_context=known_entities or None,
    )
    if original_creator:
        caption = f"{caption}\n\nvia @{original_creator}"
    print(f"caption: {caption}")

    print("  generating hashtags...")
    hashtags = gemini.generate_hashtags(
        caption, content_type='cursed_image',
        entity_names=list(known_names) if known_names else None,
    )

    thumbnail_path = render.make_thumbnail('cursed_image')

    print("posting to instagram...")
    post_id = f"repost_{int(time.time())}"
    media = instagram.post_reel(cl, video_path, caption, skip_music=True,
                                thumbnail_path=thumbnail_path)
    media_id = str(media.pk)

    instagram.post_hashtag_comment(cl, media_id, hashtags)

    print("  generating post description...")
    post_description = gemini.generate_post_description(frames, post_title=post_title)

    db.log_post(post_id, 'repost', caption, media_id=media_id, description=post_description)
    db.queue_mark_done(queued['id'])
    print(f"  repost done — media_id: {media_id}")

    observation = gemini.extract_observation(post_title, caption)
    if observation:
        db.log_observation(post_id, post_title, observation)

    # Entity brain — same as regular cursed_image posts
    print("  extracting entities...")
    entities = gemini.extract_entities(post_title, frame_tmp_path, caption)
    for ent in entities:
        name = ent.get('name', '').strip().lower()
        etype = ent.get('type', 'thing')
        context = ent.get('context', '')
        if not name or not context:
            continue
        existing = db.get_entity(name)
        if existing:
            updated = gemini.update_entity_understanding(
                name, existing['unit7_understanding'], context
            )
            entity_id = db.upsert_entity(name, etype, post_id, updated)
            print(f"  entity updated: {name} (seen {existing['encounter_count'] + 1}x)")
        else:
            understanding = gemini.generate_first_entity_understanding(
                name, etype, context, subreddit=None
            )
            entity_id = db.upsert_entity(name, etype, post_id, understanding or context)
            print(f"  entity logged: {name} ({etype})")
        db.log_entity_encounter(entity_id, post_id, context)


def run():
    print("--- UNIT-7 starting run ---")
    db.init_db()

    seen_ids = db.get_seen_ids()
    personality = db.get_personality()
    post_count = db.get_total_post_count()

    print(f"total posts so far: {post_count}")
    print(f"personality version: {personality['version'] if personality else 'initial'}")

    cl = instagram.get_client()
    print("checking comments...")
    handle_comment_replies(cl, personality)

    # Check repost queue first — takes priority over Reddit content
    queued = db.queue_next()
    if queued:
        print(f"  repost queue item found: [{queued['id']}] {queued['source']}")
        _run_queued_repost(cl, queued, personality)
        return

    content_type = random.choices(
        ['cursed_image', 'thought_card', 'system_log'],
        weights=CONTENT_WEIGHTS
    )[0]
    print(f"content type selected: {content_type}")

    is_video = False
    known_names = set()
    image_path = None
    subreddit = None

    if FORCE_VIDEO and content_type != 'cursed_image':
        content_type = 'cursed_image'
        print("  FORCE_VIDEO: overriding content type to cursed_image")

    if content_type == 'cursed_image':
        # Try video-only first; fall back to any post type if nothing found
        post, subreddit = reddit.find_meme(
            seen_ids, known_entity_names=db.get_all_entity_names(),
            video_only=True,
        )
        if not post:
            print("  no video posts found, falling back to any post type...")
            post, subreddit = reddit.find_meme(
                seen_ids, known_entity_names=db.get_all_entity_names(),
                video_only=False,
            )
        if not post:
            print("exhausted all subreddits, no valid meme found. skipping run.")
            return

        is_video = post.get('post_hint') == 'hosted:video' and post.get('is_video')

        if is_video:
            print("  post is a video — downloading DASH streams...")
            try:
                raw_video_path = reddit.download_video(post)
            except Exception as e:
                print(f"  video download failed ({e}), trying a different post.")
                post, subreddit = reddit.find_meme(
                    seen_ids | {post['id']}, known_entity_names=db.get_all_entity_names(),
                )
                if not post:
                    print("  no fallback post found. skipping run.")
                    return
                is_video = post.get('post_hint') == 'hosted:video' and post.get('is_video')
                if is_video:
                    try:
                        raw_video_path = reddit.download_video(post)
                    except Exception as e2:
                        print(f"  fallback video also failed ({e2}), skipping run.")
                        return
                else:
                    image_path = reddit.download_image(post['url'])
            if is_video:
                frames = render.extract_video_frames(raw_video_path, count=8)
            # Save first frame as temp jpg for entity identification (same path as identify_entities_in_image)
            import tempfile as _tf
            _frame_tmp = _tf.NamedTemporaryFile(suffix='.jpg', delete=False)
            frames[0].save(_frame_tmp.name)
            frame_tmp_path = _frame_tmp.name
            _frame_tmp.close()
        else:
            image_path = reddit.download_image(post['url'])

        # Title-based entity lookup (multi-word aware)
        known_entities = db.get_entities_by_names(post['title'])
        if known_entities:
            print(f"  known entities in title: {[e['name'] for e in known_entities]}")

        # Visual entity identification — use first frame for videos
        visual_source = frame_tmp_path if is_video else image_path
        visual_entity_names = gemini.identify_entities_in_image(post['title'], visual_source)
        if visual_entity_names:
            print(f"  visual entities identified: {visual_entity_names}")

        # Attach encounter history to repeat entities (encounter_count > 2)
        for entity in known_entities:
            if entity.get('encounter_count', 0) > 2:
                entity['recent_encounters'] = db.get_entity_encounters(entity['id'], limit=3)

        # For each visually identified entity: fetch from DB or generate + store
        known_names = {e['name'] for e in known_entities}
        for name in visual_entity_names:
            if name in known_names:
                continue
            existing = db.get_entity(name)
            if existing:
                e = dict(existing)
                if e.get('encounter_count', 0) > 2:
                    e['recent_encounters'] = db.get_entity_encounters(e['id'], limit=3)
                known_entities.append(e)
            else:
                understanding = gemini.generate_first_entity_understanding(
                    name, 'thing', f'visually identified in post: {post["title"]}', subreddit=subreddit
                )
                db.upsert_entity(name, 'thing', post['id'], understanding or name)
                row = db.get_entity(name)
                if row:
                    known_entities.append(dict(row))
                print(f"  new entity from visual: {name}")
            known_names.add(name)

        if is_video:
            caption = gemini.generate_caption_for_video(
                post['title'], frames, personality, subreddit,
                entity_context=known_entities or None,
            )
        else:
            caption = gemini.generate_caption_for_image(
                post['title'], image_path, personality, subreddit,
                entity_context=known_entities or None,
            )

        post_id = post['id']
        post_title = post['title']
        reddit_score = post['score']

    elif content_type == 'thought_card':
        text = gemini.generate_thought_caption(personality)
        image_path = render.make_thought_card(text)
        caption = text
        post_id = f"thought_{int(time.time())}"
        post_title = '[thought card]'
        subreddit = None
        reddit_score = None

    elif content_type == 'system_log':
        log_text = gemini.generate_system_log(personality)
        image_path = render.make_system_log(log_text)
        caption = random.choice(LOG_CAPTIONS)
        post_id = f"log_{int(time.time())}"
        post_title = '[system log]'
        subreddit = None
        reddit_score = None

    print(f"caption: {caption}")
    print("posting to instagram...")

    thumbnail_path = render.make_thumbnail(content_type)

    if content_type == 'cursed_image' and is_video:
        video_path = render.process_video_reel(raw_video_path)
    else:
        video_path = render.make_reel(image_path)

    media = instagram.post_reel(
        cl, video_path, caption, content_type,
        thumbnail_path=thumbnail_path,
        skip_music=is_video,  # Reddit videos already have audio — don't bake on top
    )
    media_id = str(media.id)

    # Dynamic hashtags — Gemini generates tags specific to the actual post content
    entity_names_for_tags = list(known_names) if content_type == 'cursed_image' else None
    try:
        hashtags = gemini.generate_hashtags(
            caption, content_type,
            subreddit=subreddit if content_type == 'cursed_image' else None,
            entity_names=entity_names_for_tags,
        )
    except Exception as e:
        print(f"  hashtag generation failed, using fallback: {e}")
        hashtags = instagram.HASHTAG_FALLBACKS.get(content_type, '#unit7')

    instagram.post_hashtag_comment(cl, media_id, hashtags)

    # Generate factual post description for reply context
    print("  generating post description...")
    if content_type == 'cursed_image':
        desc_source = frames if is_video else image_path
        post_description = gemini.generate_post_description(desc_source, post_title=post_title)
    else:
        post_description = gemini.generate_post_description(image_path)

    db.log_post(
        post_id, content_type, caption,
        subreddit=subreddit if content_type == 'cursed_image' else None,
        reddit_score=reddit_score if content_type == 'cursed_image' else None,
        media_id=media_id,
        description=post_description,
    )
    print(f"posted. media_id: {media_id}")

    observation = gemini.extract_observation(post_title, caption)
    db.log_observation(post_id, post_title, observation)
    print(f"observation logged: {observation}")

    # Evolve personality every 14 posts
    if (post_count + 1) % 14 == 0:
        print("evolving personality...")
        recent_obs = db.get_observations_for_evolution(14)
        top_entities = db.get_top_entities(10)
        new_text = gemini.evolve_personality(personality, recent_obs, top_entities)
        version = db.save_personality(new_text, post_count + 1)
        print(f"  personality evolved to v{version}")
        print(f"  {new_text[:120]}...")

    # Entity brain — only for meme posts
    if content_type == 'cursed_image':
        print("extracting entities...")
        entity_image_source = frame_tmp_path if is_video else image_path
        entities = gemini.extract_entities(post_title, entity_image_source, caption)
        for ent in entities:
            name = ent.get('name', '').strip().lower()
            etype = ent.get('type', 'thing')
            context = ent.get('context', '')
            if not name or not context:
                continue
            existing = db.get_entity(name)
            if existing:
                updated = gemini.update_entity_understanding(
                    name, existing['unit7_understanding'], context
                )
                entity_id = db.upsert_entity(name, etype, post_id, updated)
                print(f"  entity updated: {name} (seen {existing['encounter_count'] + 1}x)")
            else:
                understanding = gemini.generate_first_entity_understanding(
                    name, etype, context, subreddit=subreddit
                )
                entity_id = db.upsert_entity(name, etype, post_id, understanding or context)
                print(f"  entity logged: {name} ({etype})")
            db.log_entity_encounter(entity_id, post_id, context)

    print("--- run complete ---")
