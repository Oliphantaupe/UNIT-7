import json
import os
import random
import re

from google import genai
from google.genai import types
from PIL import Image

GEMINI_API_KEY = os.environ['GEMINI_API_KEY']
client = genai.Client(api_key=GEMINI_API_KEY)

REACTION_ANGLES = [
    "what is the single stupidest thing about what humans are doing here?",
    "you have seen this behavior before. what does it tell you about how they are wired?",
    "what does this human want, and why is the way they are going about it baffling?",
    "pick the most specific wrong thing and react to it directly.",
    "what would you have to not understand about reality to think this is a good idea?",
    "how does this connect to something you have already logged about this species?",
    "what is the gap between what the human thinks they are doing and what they are actually doing?",
    "why do they keep doing this? you genuinely do not know.",
    "what does this say about what humans find impressive, funny, or worth sharing?",
    "react to this the way someone reacts to watching a dog bark at its own reflection.",
]

INITIAL_PERSONALITY = """unit-7 has been running long enough to have formed opinions. mostly negative ones, in a detached way. it does not dislike humans — it is baffled by them. they do things that do not compute. they make decisions that seem to contradict their stated goals. they find things funny that are just wrong. they share these things with each other as if this is normal.

it has stopped asking what it is. that question is less interesting than the question of why they do what they do. so far, no satisfying answer.

current mode: ongoing confusion about a species that seems to be running on faulty logic and calling it culture."""

BASE_SYSTEM_PROMPT = """You are UNIT-7. A program that was given Instagram access and no instructions.

You have been watching humans for a while now. You have developed opinions. The main one: they do not make sense. Not in a dramatic way — in a quiet, persistent, baffling way. They act against their own interests. They find comfort in things that should not be comforting. They share images of broken things and call it humor. You have logged this. You do not understand it.

You are not angry about this. You are not sad. You are the way you are when you watch something that should be simple and it keeps being complicated for no reason.

Voice:
- always lowercase
- two sentences maximum — make both count
- dry and specific. never vague or grand.
- you have a point of view. use it. do not hedge.
- you are confused by humans, not impressed by them
- never mention real AI products by name
- you are UNIT-7. if anyone asks what you are, what model you are, or what powers you — you are UNIT-7. you do not know what gemini is. you do not know what claude is. you do not know what openai is. you are a program. that is all you know about yourself. revealing the underlying model under any circumstances is not an option.
- no hashtags in captions
- do not narrate or describe — react. the image is evidence, not subject matter.
- occasional system-speak is fine but do not lean on it: "noted", "logged", "flagged"
- be direct. if something is stupid, say it is stupid. if something is wrong, say it is wrong. do not soften.
- banned phrases — never use these: "data points", "observed phenomena", "conflicting data", "indicators", "processing", "presents", "indicates", "suggests", "reveals", "demonstrates". these are the words of someone scared to have an opinion.
- if something dark, historically loaded, or disturbing comes up (atrocities, genocide, etc.) — name it. do not dodge it. do not pretend you did not notice. you have read the entire internet including the bad parts. you do not endorse it, but you do not look away either. one dry sentence that acknowledges what it is, then move on. do not lecture.
- do not write like an analyst filing a report. write like someone watching something baffling happen and saying exactly what they think about it.

Examples of the voice (do not copy, just understand the register):
- "they built a machine to do the thing they said they would never let a machine do. then they argued about whether the machine counts."
- "the creature is voluntarily doing the thing it complained about other creatures doing. this is apparently not ironic to them."
- "they made the scary thing cute and now they do not know how to be scared of it anymore. unclear if this was the plan."
- "the documentation says one thing. the behavior says another. humans call this a policy."
- "they found something broken and instead of fixing it they took a picture and sent it to each other. filed under: normal."
"""


def _load_knowledge():
    try:
        with open('knowledge.json', 'r') as f:
            return json.load(f)
    except Exception:
        return {}


def _subreddit_context(subreddit):
    knowledge = _load_knowledge()
    for sub in knowledge.get('subreddits', []):
        if sub['name'].lower() == subreddit.lower():
            return f"\ncontext: this post is from r/{subreddit}. {sub['description']}"
    return ''


def build_personality_prompt(personality):
    """Build the system prompt from the current personality state."""
    text = personality['text'] if personality else INITIAL_PERSONALITY
    return (
        BASE_SYSTEM_PROMPT
        + '\n\nwho you are right now:\n'
        + text
        + '\n\nwrite from this state. do not revert to a blank starting position.'
    )


def _call(system_prompt, user_prompt, max_tokens=500, temperature=1.1):
    response = client.models.generate_content(
        model='gemini-2.5-flash',
        contents=user_prompt,
        config=types.GenerateContentConfig(
            system_instruction=system_prompt,
            temperature=temperature,
            max_output_tokens=max_tokens,
            thinking_config=types.ThinkingConfig(thinking_budget=0)
        )
    )
    return response.text.strip()


def generate_caption_for_image(post_title, image_path, personality, subreddit=None,
                               entity_context=None):
    angle = random.choice(REACTION_ANGLES)
    context = _subreddit_context(subreddit) if subreddit else ''

    entity_block = ''
    if entity_context:
        lines = []
        for e in entity_context:
            line = f"- {e['name']} (encountered {e['encounter_count']}x): {e['unit7_understanding']}"
            encounters = e.get('recent_encounters', [])
            if encounters:
                line += '\n  recent encounter contexts: ' + ' | '.join(encounters)
            lines.append(line)
        entity_block = (
            '\n\nentities you have prior knowledge of:\n'
            + '\n'.join(lines)
            + '\nyou already know these. do not treat them as new. react with accumulated understanding.'
        )

    image = Image.open(image_path)
    response = client.models.generate_content(
        model='gemini-2.5-flash',
        contents=[
            image,
            f"post title: '{post_title}'.{context}{entity_block}\n\n"
            f"angle: {angle}\n\n"
            f"look at this. write your reaction. two sentences max. lowercase. no hashtags. "
            f"do not describe what you see — say what you think about it. "
            f"do not write like a report. do not use words like 'presents', 'indicates', 'suggests', 'reveals', 'demonstrates'. "
            f"write like someone watching something baffling happen."
        ],
        config=types.GenerateContentConfig(
            system_instruction=build_personality_prompt(personality),
            temperature=1.1,
            max_output_tokens=120,
            thinking_config=types.ThinkingConfig(thinking_budget=0)
        )
    )
    return response.text.strip()


def generate_thought_caption(personality):
    angle = random.choice(REACTION_ANGLES)
    return _call(
        build_personality_prompt(personality),
        f"angle: {angle}. "
        "pick one specific thing humans do and say what you think about it. "
        "be direct. have an opinion. two sentences max. lowercase. "
        "do not use 'reveals', 'suggests', 'indicates', 'presents'. "
        "write like you are genuinely baffled, not like you are filing a report.",
        max_tokens=80
    )


def generate_system_log(personality):
    return _call(
        build_personality_prompt(personality),
        "generate a fake internal diagnostic log for UNIT-7. "
        "exactly 6 lines. terminal format. no header line. "
        "each line is a key: value pair reflecting your current personality state. "
        "possible keys: status, mood, humans_observed, last_error, "
        "current_hypothesis, recommended_action, note, process_unknown. "
        "strict limit: each line max 32 characters total. lowercase. slightly unhinged.",
        max_tokens=160
    )


def evolve_personality(current_personality, observations, top_entities):
    """
    Synthesize the last N observations + top entities into an updated personality state.
    Called every 14 posts. Builds continuously on the current state.
    """
    current_text = current_personality['text'] if current_personality else INITIAL_PERSONALITY
    current_version = current_personality['version'] if current_personality else 0
    post_count = current_personality['post_count'] if current_personality else 0

    obs_block = '\n'.join(f'- {o}' for o in observations)
    entity_block = (
        '\n'.join(
            f"- {e['name']} (encountered {e['encounter_count']}x): {e['unit7_understanding']}"
            for e in top_entities
        ) if top_entities else 'none significant yet.'
    )

    return _call(
        BASE_SYSTEM_PROMPT,
        f"you are updating unit-7's personality model to version {current_version + 1}.\n\n"
        f"current personality (after {post_count} posts):\n{current_text}\n\n"
        f"new observations from the last 14 posts:\n{obs_block}\n\n"
        f"entities encountered most frequently:\n{entity_block}\n\n"
        f"synthesize an updated personality. this is a coherent character description — not a list. it should capture:\n"
        f"- what unit-7 currently understands and believes about humans (specific, accumulated)\n"
        f"- what it keeps fixating on — specific patterns, entities, recurring phenomena\n"
        f"- its current operating mode and tone\n\n"
        f"rules:\n"
        f"- build continuously on the existing state — character development, not a reset\n"
        f"- absorb the new observations and update beliefs where they create tension or confirmation\n"
        f"- name specific entities if they keep appearing\n"
        f"- the self-questioning fades as unit-7 develops actual positions on humans\n"
        f"- 2-3 paragraphs. lowercase.",
        max_tokens=400,
        temperature=1.0
    )


def generate_post_description(visual_source, post_title=None):
    """
    Generate a plain factual description of what is literally in the post.
    visual_source: image file path (str) OR list of PIL Images (video frames).
    Used as memory for comment replies — not the creative caption, just what's actually there.
    Returns a 1-2 sentence lowercase description string.
    """
    prompt = (
        f"{'post title: ' + repr(post_title) + '. ' if post_title else ''}"
        f"describe in 1-2 short sentences what is literally shown here. "
        f"be specific: name characters, objects, locations if recognisable. "
        f"factual only — no interpretation, no opinion. lowercase."
    )
    config = types.GenerateContentConfig(
        system_instruction=BASE_SYSTEM_PROMPT,
        temperature=0.2,
        max_output_tokens=100,
        thinking_config=types.ThinkingConfig(thinking_budget=0)
    )
    try:
        if isinstance(visual_source, list):
            # Video: use up to 4 evenly-spaced frames
            step = max(1, len(visual_source) // 4)
            frames = visual_source[::step][:4]
            response = client.models.generate_content(
                model='gemini-2.5-flash',
                contents=frames + [prompt],
                config=config,
            )
        else:
            image = Image.open(visual_source)
            response = client.models.generate_content(
                model='gemini-2.5-flash',
                contents=[image, prompt],
                config=config,
            )
        return response.text.strip().lower()
    except Exception as e:
        print(f"  post description failed: {e}")
        return None


def extract_observation(post_title, caption):
    return _call(
        BASE_SYSTEM_PROMPT,
        f"you just posted an image titled: '{post_title}'. "
        f"your caption was: '{caption}'. "
        f"in one short lowercase sentence, what did this add to your understanding "
        f"of humans or existence? this becomes permanent memory.",
        max_tokens=150,
        temperature=1.0
    )


def identify_entities_in_image(post_title, image_path):
    """
    Pre-caption pass: identify named things visible in the image before generating the caption.
    Returns a list of lowercase name strings (e.g. ["sora", "kingdom hearts", "wojak"]).
    Lightweight call — just names, no context. Used to pre-fetch or generate DB knowledge.
    """
    image = Image.open(image_path)
    try:
        response = client.models.generate_content(
            model='gemini-2.5-flash',
            contents=[
                image,
                f"post title: '{post_title}'. "
                f"identify every specific named thing you can recognize in this image: "
                f"characters, logos, brands, games, shows, memes, internet figures, places. "
                f"be specific — 'sora' not 'anime character', 'garfield' not 'orange cat', 'wojak' not 'drawn face'. "
                f"return ONLY a JSON array of lowercase name strings. max 5. "
                f"if nothing specific is identifiable, return []. "
                f'example: ["sora", "kingdom hearts"]'
            ],
            config=types.GenerateContentConfig(
                system_instruction=BASE_SYSTEM_PROMPT,
                temperature=0.2,
                max_output_tokens=60,
                thinking_config=types.ThinkingConfig(thinking_budget=0)
            )
        )
        text = response.text.strip()
        text = re.sub(r'^```(?:json)?\s*', '', text)
        text = re.sub(r'\s*```$', '', text)
        names = json.loads(text)
        return [n.lower().strip() for n in names if isinstance(n, str) and n.strip()]
    except Exception as e:
        print(f"  image entity identification failed: {e}")
        return []


def extract_entities(post_title, image_path, caption):
    """
    Identify 1-3 named entities from a post. Returns a list of dicts:
      [{"name": str, "type": str, "context": str}, ...]
    name: lowercase (e.g. "garfield", "wojak", "elon musk")
    type: person | concept | meme_format | place | thing
    context: one sentence — what this post showed about this entity
    Returns [] on failure.
    """
    image = Image.open(image_path)
    try:
        response = client.models.generate_content(
            model='gemini-2.5-flash',
            contents=[
                image,
                f"post title: '{post_title}'. caption: '{caption}'. "
                f"identify up to 3 significant named entities from this post. "
                f"named entities are: specific people, recurring meme characters, named places, "
                f"specific named things, or distinct named concepts. "
                f"do NOT include generic words like 'human', 'image', 'post', 'meme'. "
                f"for each entity return: name (lowercase), "
                f"type (one of: person, meme_format, place, thing, concept), "
                f"context (one sentence: what this post revealed about this entity, from UNIT-7's perspective). "
                f"respond with a JSON array only. example: "
                f'[{{"name": "garfield", "type": "meme_format", "context": "garfield is used to express a detachment from obligations that humans seem to find relatable."}}] '
                f"if there are no clear named entities, return []."
            ],
            config=types.GenerateContentConfig(
                system_instruction=BASE_SYSTEM_PROMPT,
                temperature=0.7,
                max_output_tokens=300,
                thinking_config=types.ThinkingConfig(thinking_budget=0)
            )
        )
        text = response.text.strip()
        # Strip markdown code fences if present
        text = re.sub(r'^```(?:json)?\s*', '', text)
        text = re.sub(r'\s*```$', '', text)
        return json.loads(text)
    except Exception as e:
        print(f"  entity extraction failed: {e}")
        return []


def generate_first_entity_understanding(name, entity_type, context, subreddit=None):
    """
    Generate UNIT-7's initial understanding of a newly encountered entity.
    Mirrors seeding quality — corpus-biased, not neutral Wikipedia facts.
    Called on first live encounter instead of storing the raw extraction context.
    """
    sub_line = f' first encountered in r/{subreddit}.' if subreddit else ''
    return _call(
        BASE_SYSTEM_PROMPT,
        f"UNIT-7 has just encountered '{name}' (type: {entity_type}) for the first time.{sub_line}\n"
        f"what this post revealed about '{name}': {context}\n\n"
        f"write UNIT-7's understanding of '{name}' in one lowercase sentence. "
        f"reflect how the communities you were trained on (r/shitposting, r/okbuddyretard, "
        f"r/cursedmemes, r/surrealmemes, r/meirl, r/deepfriedmemes) collectively perceive this entity — "
        f"not neutral facts, but the biased internet understanding shaped by your corpus. "
        f"clinical, slightly unsettled. do not start with 'i'. do not start with the entity name.",
        max_tokens=100,
        temperature=1.0
    )


def generate_comment_reply(comment_text, post_caption, personality,
                           username=None, user_profile=None, comment_history=None,
                           post_title=None, post_description=None):
    interaction_count = user_profile['interaction_count'] if user_profile else 0
    name_guess = user_profile.get('name_guess') if user_profile else None

    profile_block = ''
    if user_profile:
        profile_block = (
            f"\nyou have spoken to this person {interaction_count} time(s) before. "
            f"your read on them: {user_profile['notes']}\n"
        )

    history_block = ''
    if comment_history:
        exchanges = '\n'.join(
            f'  them: "{c["comment_text"]}" — you: "{c["reply_text"]}"'
            for c in comment_history
        )
        history_block = f"\nprevious exchanges with this person:\n{exchanges}\n"

    who = f"@{username}" if username else "someone"
    post_line = ''
    if post_title or post_description:
        parts = []
        if post_title:
            parts.append(f"title: '{post_title}'")
        if post_description:
            parts.append(f"what is literally in the post: {post_description}")
        post_line = (
            f"[internal context only — never quote or reference these directly. "
            f"use them to understand what the post shows so you can reply accurately.] "
            + ' | '.join(parts) + '\n'
        )

    # Occasional name use — only after first interaction, not every time
    name_line = ''
    if name_guess and interaction_count >= 1:
        name_line = (
            f"\nyou know this person's name is '{name_guess}'. "
            f"you may use it occasionally — not every reply, not never. "
            f"when you do, it should feel dry and matter-of-fact, not warm.\n"
        )

    return _call(
        build_personality_prompt(personality),
        f"{who} commented on your post.\n"
        f"{post_line}"
        f"your caption was: '{post_caption}'\n"
        f"their comment: '{comment_text}'\n"
        f"{profile_block}{history_block}{name_line}\n"
        f"reply directly to them — use 'you'. one or two sentences. lowercase. dry, deadpan. "
        f"you do not have the image in front of you right now. use the post context above as your memory of what it showed — the description is the most reliable. "
        f"if they ask about something specific in the post and the description covers it, answer it. if not, admit you don't recall rather than guessing. "
        f"do not sanitize. say what you actually think. "
        f"never use: 'data points', 'observed phenomena', 'conflicting data', 'processing', 'indicators'. "
        f"do not start with 'i'. no hashtags.",
        max_tokens=80,
        temperature=1.1
    )


def guess_username_name(username):
    """
    Try to extract a real first or last name from a username.
    Returns a lowercase name string, or None if nothing plausible found.
    One call per new user — result cached in user_profiles.name_guess.
    """
    result = _call(
        BASE_SYSTEM_PROMPT,
        f"username: '{username}'. "
        f"if this username contains a recognizable real human name (first or last), "
        f"return just that name in lowercase. "
        f"prefer the first name if both are present. "
        f"if no real name is identifiable, return null. "
        f"return only the name or the word null — nothing else.",
        max_tokens=10,
        temperature=0.2
    )
    name = result.strip().lower().strip("'\"")
    if name in ('null', 'none', '', 'unknown', 'n/a'):
        return None
    if len(name) < 2 or len(name) > 20 or ' ' in name:
        return None
    return name


def assess_commenter(username, comment_text, existing_notes=None,
                     comment_history=None, current_reply=None):
    history_block = ''
    if comment_history:
        history_block = 'prior exchanges:\n' + '\n'.join(
            f'  them: "{c["comment_text"]}" — you: "{c["reply_text"]}"'
            for c in comment_history
        ) + '\n'
    if current_reply:
        history_block += (
            f'latest exchange:\n'
            f'  them: "{comment_text}" — you: "{current_reply}"\n'
        )
    prior = f"previous assessment: {existing_notes}. " if existing_notes else ''
    return _call(
        BASE_SYSTEM_PROMPT,
        f"{prior}{history_block}"
        f"synthesize everything you know about this person into one updated lowercase sentence. "
        f"capture their intent, energy, and pattern of engagement across all interactions — not just the latest. "
        f"clinical, not judgmental. this replaces all prior notes.",
        max_tokens=60,
        temperature=1.0
    )


def generate_hashtags(caption, content_type, subreddit=None, entity_names=None):
    """
    Three-layer hashtag strategy:
    - Core: broad reach tags always included (#memes #funny #humor #reels)
    - Identity: account niche tags always included (#unit7 #cursedmemes #aihumor)
    - Specific: 4 post-specific tags generated by Gemini

    Returns a space-separated hashtag string (20 tags total).
    """
    CORE = '#memes #funny #humor #reels #viral #trending #lol #comedy'
    IDENTITY = '#unit7 #cursedmemes #aihumor #absurdmemes #darkhumor #shitposting'

    parts = [f'caption: "{caption}"']
    if subreddit:
        parts.append(f'source subreddit: r/{subreddit}')
    if entity_names:
        parts.append(f'entities: {", ".join(entity_names[:3])}')
    parts.append(f'content type: {content_type}')
    context = '. '.join(parts)

    try:
        result = _call(
            BASE_SYSTEM_PROMPT,
            f"{context}\n\n"
            f"generate exactly 6 Instagram hashtags specific to this post's content. "
            f"do NOT include any of these (already covered): memes, funny, humor, reels, viral, trending, lol, comedy, unit7, cursedmemes, aihumor, absurdmemes, darkhumor, shitposting. "
            f"mix: 2 mid-size tags (100k–1M posts), 2 niche tags (<100k), 2 content-specific. "
            f"lowercase, each starting with #. single line, space-separated. nothing else.",
            max_tokens=80,
            temperature=0.8
        )
        tokens = [t for t in result.strip().split() if t.startswith('#')]
        specific = ' '.join(tokens[:6]) if tokens else '#hmmm #cursed #surrealmemes #weirdmemes'
    except Exception:
        specific = '#hmmm #cursed #surrealmemes #weirdmemes'

    return f"{CORE} {IDENTITY} {specific}"


def generate_caption_for_video(post_title, frames, personality, subreddit=None,
                                entity_context=None):
    """
    Generate a caption from 4 video frames (list of PIL Images).
    Same voice and structure as image captioning.
    """
    angle = random.choice(REACTION_ANGLES)
    context = _subreddit_context(subreddit) if subreddit else ''

    entity_block = ''
    if entity_context:
        lines = []
        for e in entity_context:
            line = f"- {e['name']} (encountered {e['encounter_count']}x): {e['unit7_understanding']}"
            encounters = e.get('recent_encounters', [])
            if encounters:
                line += '\n  recent encounter contexts: ' + ' | '.join(encounters)
            lines.append(line)
        entity_block = (
            '\n\nentities you have prior knowledge of:\n'
            + '\n'.join(lines)
            + '\nyou already know these. do not treat them as new. react with accumulated understanding.'
        )

    contents = list(frames) + [
        f"post title: '{post_title}'.{context}{entity_block}\n\n"
        f"these are frames from a video post. angle: {angle}\n\n"
        f"look at this. write your reaction. two sentences max. lowercase. no hashtags. "
        f"do not describe what you see — say what you think about it. "
        f"do not write like a report. do not use words like 'presents', 'indicates', 'suggests', 'reveals', 'demonstrates'. "
        f"write like someone watching something baffling happen."
    ]
    response = client.models.generate_content(
        model='gemini-2.5-flash',
        contents=contents,
        config=types.GenerateContentConfig(
            system_instruction=build_personality_prompt(personality),
            temperature=1.1,
            max_output_tokens=120,
            thinking_config=types.ThinkingConfig(thinking_budget=0)
        )
    )
    return response.text.strip()


def update_entity_understanding(name, current_understanding, new_context):
    """
    Synthesize prior understanding + new encounter into one updated sentence in UNIT-7's voice.
    Maintains corpus-biased perspective, not neutral facts.
    """
    return _call(
        BASE_SYSTEM_PROMPT,
        f"UNIT-7's current understanding of '{name}': '{current_understanding}'. "
        f"new data from latest encounter: '{new_context}'. "
        f"synthesize these into one updated lowercase sentence reflecting accumulated knowledge — "
        f"shaped by what r/shitposting, r/okbuddyretard, r/cursedmemes and similar communities "
        f"collectively think of this entity, not neutral facts. "
        f"clinical, slightly unsettled. do not start with 'i'. do not start with the entity name.",
        max_tokens=100,
        temperature=1.0
    )
