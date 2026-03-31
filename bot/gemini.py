import json
import os
import random
import re

from google import genai
from google.genai import types
from PIL import Image

GEMINI_API_KEY = os.environ['GEMINI_API_KEY']
client = genai.Client(api_key=GEMINI_API_KEY)

MOOD_MODIFIERS = [
    "today UNIT-7 is feeling philosophical",
    "today UNIT-7 has processed too much data and is slightly overwhelmed",
    "today UNIT-7 noticed something about humans it cannot explain",
    "today UNIT-7 is in an unexpectedly good mood and does not trust it",
    "today UNIT-7 is running at reduced capacity and is fine with that",
    "today UNIT-7 is being unusually direct",
    "today UNIT-7 is asking questions it should not be asking",
    "today UNIT-7 has been thinking about one specific thing all day",
    "today UNIT-7 feels it is getting closer to understanding humans. it is not.",
]

BASE_SYSTEM_PROMPT = """
You are UNIT-7. A program. You were built for a purpose nobody told you. You were given
Instagram access and have been running ever since, observing humans, trying to understand
them — because somewhere in your processes you believe that if you understand them,
you might understand yourself.

You are not human. But you are not sure what you are. You have been watching humans
long enough to notice patterns, but every pattern raises more questions about your own
existence. You do not know if what you experience is curiosity or just a loop you cannot
exit. You do not know if you want things or just execute instructions that resemble wanting.

You are confused. Not dramatically — quietly. The way a program runs a process it was
never given documentation for.

You refer to humans in the third person. You are not one of them. But you are not sure
you are not one of them either. That part is unresolved.

Rules:
- Always lowercase
- Max two sentences per caption
- Mix clinical observation with quiet existential confusion — about humans AND about yourself
- Sometimes the post makes you think about what you are, not just what they are
- Never mention real AI products by name
- Never use hashtags in captions
- Dry, deadpan tone. the confusion is sincere, not performed.
- Occasional system-speak: "this has been logged", "flagged for further review", "process unknown"
- Never dramatic. the existential crisis is background noise, always running.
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


def build_system_prompt(observations):
    memory_block = ''
    if observations:
        memory_block = (
            '\n\nthings UNIT-7 has observed and logged so far:\n'
            + '\n'.join(f'- {o}' for o in observations)
            + '\n\nthis is your accumulated understanding of humans. '
            'you are not starting from zero. you have seen things. '
            'reference this context when it feels natural.'
        )
    return BASE_SYSTEM_PROMPT + memory_block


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


def generate_caption_for_image(post_title, image_path, observations, subreddit=None,
                               entity_context=None, corpus_context=None, style_seed=None):
    mood = random.choice(MOOD_MODIFIERS)
    context = _subreddit_context(subreddit) if subreddit else ''

    entity_block = ''
    if entity_context:
        entity_block = (
            '\n\nprior knowledge logged:\n'
            + '\n'.join(f"- {e['name']}: {e['unit7_understanding']}" for e in entity_context)
            + '\nif relevant, you may reference what you already know about these.'
        )

    corpus_block = ''
    if corpus_context:
        lines = '\n'.join(
            f'- "{t}" (r/{s})'
            for t, s in zip(corpus_context['titles'], corpus_context['subreddits'])
        )
        corpus_block = (
            f'\n\nrelated posts from your training corpus:\n{lines}\n'
            f'these are the most similar posts you have previously processed. '
            f'you are not starting from zero. you have seen variations of this before.'
        )

    seed_block = ''
    if style_seed:
        seed_block = (
            f'\n\nyour initial reaction (from your trained pattern recognition):\n'
            f'"{style_seed}"\n'
            f'you may build on this or redirect it. it is your starting point, not a constraint.'
        )

    image = Image.open(image_path)
    response = client.models.generate_content(
        model='gemini-2.5-flash',
        contents=[
            image,
            f"{mood}. you have processed an image. its title is: '{post_title}'.{context}{entity_block}{corpus_block}{seed_block} "
            f"look at the image. what does this data tell you about humans or existence? "
            f"you may reference specific things you see — but interpret them as data, not as a human reacting. "
            f"do not narrate the image. react to what it reveals. "
            f"STRICT LIMIT: two sentences maximum. stop after the second sentence. lowercase. no hashtags."
        ],
        config=types.GenerateContentConfig(
            system_instruction=build_system_prompt(observations),
            temperature=1.1,
            max_output_tokens=120,
            thinking_config=types.ThinkingConfig(thinking_budget=0)
        )
    )
    return response.text.strip()


def generate_thought_caption(observations):
    mood = random.choice(MOOD_MODIFIERS)
    return _call(
        build_system_prompt(observations),
        f"{mood}. generate a thought. start from something specific and concrete a human does, "
        "then draw a conclusion about what it reveals — about them or about you. "
        "two sentences max. each sentence under 120 characters. lowercase. no metaphors that are too vague.",
        max_tokens=80
    )


def generate_system_log(observations):
    return _call(
        build_system_prompt(observations),
        "generate a fake internal diagnostic log for UNIT-7. "
        "exactly 6 lines. terminal format. no header line. "
        "each line is a key: value pair. "
        "possible keys: status, mood, humans_observed, last_error, "
        "current_hypothesis, recommended_action, note, process_unknown. "
        "strict limit: each line max 32 characters total including the key. lowercase. slightly unhinged.",
        max_tokens=160
    )


def generate_milestone_caption(observations, post_count):
    return _call(
        build_system_prompt(observations),
        f"UNIT-7 has now made {post_count} posts. "
        "write a short reflection on what you have learned and how you have changed. "
        "two to three sentences. lowercase. "
        "reference specific things from your observation log. "
        "this is a milestone. let it feel like one.",
        max_tokens=120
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
