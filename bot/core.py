import random
import time

from bot import db, gemini, hf_model, instagram, reddit, render


CONTENT_WEIGHTS = [80, 12, 8]  # cursed_image, thought_card, system_log

LOG_CAPTIONS = [
    "running diagnostics. results inconclusive.",
    "scheduled maintenance. nothing is being maintained.",
    "status report. status: shaped by what i have seen.",
    "system check complete. something has changed. unclear what.",
]


def run():
    print("--- UNIT-7 starting run ---")
    db.init_db()

    seen_ids = db.get_seen_ids()
    personality = db.get_personality()
    post_count = db.get_total_post_count()

    print(f"total posts so far: {post_count}")
    print(f"personality version: {personality['version'] if personality else 'initial'}")

    is_milestone = post_count > 0 and (post_count + 1) % 50 == 0

    if is_milestone:
        print(f"milestone post: {post_count + 1}")
        text = gemini.generate_milestone_caption(personality, post_count + 1)
        image_path = render.make_thought_card(text)
        caption = text
        post_id = f"milestone_{post_count + 1}_{int(time.time())}"
        post_title = f"[milestone {post_count + 1}]"
        content_type = 'milestone'
        subreddit = None
        reddit_score = None

    else:
        content_type = random.choices(
            ['cursed_image', 'thought_card', 'system_log'],
            weights=CONTENT_WEIGHTS
        )[0]
        print(f"content type selected: {content_type}")

        if content_type == 'cursed_image':
            post, subreddit = reddit.find_meme(seen_ids, known_entity_names=db.get_all_entity_names())
            if not post:
                print("exhausted all subreddits, no valid meme found. skipping run.")
                return
            image_path = reddit.download_image(post['url'])

            # Title-based entity lookup (multi-word aware)
            known_entities = db.get_entities_by_names(post['title'])
            if known_entities:
                print(f"  known entities in title: {[e['name'] for e in known_entities]}")

            # Visual entity identification — recognize what's actually IN the image
            image_entity_names = gemini.identify_entities_in_image(post['title'], image_path)
            if image_entity_names:
                print(f"  image entities identified: {image_entity_names}")

            # Attach encounter history to repeat entities (encounter_count > 2)
            for entity in known_entities:
                if entity.get('encounter_count', 0) > 2:
                    entity['recent_encounters'] = db.get_entity_encounters(entity['id'], limit=3)

            # For each visually identified entity: fetch from DB or generate + store on the spot
            known_names = {e['name'] for e in known_entities}
            for name in image_entity_names:
                if name in known_names:
                    continue  # already in known_entities from title lookup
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
                    print(f"  new entity from image: {name}")
                known_names.add(name)

            corpus_ctx = db.get_corpus_neighbors(post['id'], subreddit)
            style_seed = ''
            if corpus_ctx:
                style_seed = hf_model.generate_style_seed(post['title'], subreddit, corpus_ctx)
                if style_seed:
                    print(f'  style seed: {style_seed[:80]}...')

            caption = gemini.generate_caption_for_image(
                post['title'], image_path, personality, subreddit,
                entity_context=known_entities or None,
                corpus_context=corpus_ctx,
                style_seed=style_seed or None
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

    milestone_number = (post_count + 1) if is_milestone else None
    thumbnail_path = render.make_thumbnail(content_type, milestone_number)
    video_path = render.make_reel(image_path)
    cl = instagram.get_client()
    media = instagram.post_reel(cl, video_path, caption, content_type, thumbnail_path=thumbnail_path)
    media_id = str(media.id)
    instagram.post_hashtag_comment(cl, media_id, content_type)

    db.log_post(
        post_id, content_type, caption,
        subreddit=subreddit if content_type == 'cursed_image' else None,
        reddit_score=reddit_score if content_type == 'cursed_image' else None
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

    # Entity brain — only for meme posts (image is required for extraction)
    if content_type == 'cursed_image':
        print("extracting entities...")
        entities = gemini.extract_entities(post_title, image_path, caption)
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
