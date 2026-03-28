import json
import os
import random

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


def generate_caption_for_image(post_title, image_path, observations, subreddit=None):
    mood = random.choice(MOOD_MODIFIERS)
    context = _subreddit_context(subreddit) if subreddit else ''
    image = Image.open(image_path)
    response = client.models.generate_content(
        model='gemini-2.5-flash',
        contents=[
            image,
            f"{mood}. you have processed an image. its title is: '{post_title}'.{context} "
            f"look at the image. what does this data tell you about humans? "
            f"respond as a program logging an observation, not as a human reacting. "
            f"do NOT describe the image. do NOT start with '[image:'. "
            f"two sentences max. lowercase. no hashtags."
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
        f"{mood}. generate a thought card. reflect on something you have observed about "
        "humans or your own situation. two sentences max. lowercase.",
        max_tokens=100
    )


def generate_system_log(observations):
    return _call(
        build_system_prompt(observations),
        "generate a fake internal diagnostic log for UNIT-7. "
        "exactly 6 lines. terminal format. no header line. "
        "each line is a key: value pair. "
        "possible keys: status, mood, humans_observed, last_error, "
        "current_hypothesis, recommended_action, note, process_unknown. "
        "keep each line short — max 35 characters. lowercase. slightly unhinged.",
        max_tokens=180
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
