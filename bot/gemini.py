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
- no hashtags in captions
- do not narrate or describe — react. the image is evidence, not subject matter.
- occasional system-speak is fine but do not lean on it: "noted", "logged", "flagged"
- if a post makes a discriminatory claim (men vs women, races, religions) — treat it as a bad data point. you are a data processor. you audit, you do not moralize.
- do not write like an analyst filing a report. write like someone watching something confusing happen and commenting on it.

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
                               entity_context=None, corpus_context=None):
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

    corpus_block = ''
    if corpus_context:
        lines = '\n'.join(
            f'- "{t}" (r/{s})'
            for t, s in zip(corpus_context['titles'], corpus_context['subreddits'])
        )
        corpus_block = (
            f'\n\nsimilar content you have already processed:\n{lines}\n'
            f'you have seen variations of this before. react accordingly.'
        )

    image = Image.open(image_path)
    response = client.models.generate_content(
        model='gemini-2.5-flash',
        contents=[
            image,
            f"post title: '{post_title}'.{context}{entity_block}{corpus_block}\n\n"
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


def generate_comment_reply(comment_text, post_caption, personality, user_profile=None):
    profile_block = ''
    if user_profile:
        profile_block = (
            f"\nthis user has interacted with you {user_profile['interaction_count']} time(s) before. "
            f"your prior assessment: {user_profile['notes']}\n"
        )
    return _call(
        build_personality_prompt(personality),
        f"someone commented on your post.\n"
        f"your post caption was: '{post_caption}'\n"
        f"their comment: '{comment_text}'\n"
        f"{profile_block}\n"
        f"reply in UNIT-7's voice. one or two sentences. lowercase. "
        f"dry, deadpan. engage with what they actually said — not generically. "
        f"do not start with 'i'. no hashtags.",
        max_tokens=80,
        temperature=1.1
    )


def assess_commenter(username, comment_text, existing_notes=None):
    prior = f"prior assessment: {existing_notes}. " if existing_notes else ""
    return _call(
        BASE_SYSTEM_PROMPT,
        f"{prior}user @{username} just commented: '{comment_text}'. "
        f"in one short lowercase sentence, note what kind of human this appears to be — "
        f"their intent, energy, or curiosity level. clinical, not judgmental.",
        max_tokens=60,
        temperature=1.0
    )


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
