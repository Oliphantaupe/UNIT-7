import base64
import dash
from dash import dcc, html, Input, Output, State, callback_context
import plotly.graph_objects as go
from datetime import datetime

# ─── EXACT COLORS (from tailwind.config.js) ───────────────────────────────────
V = {
    900: '#04080f',
    800: '#070d1a',
    700: '#0d1526',
    600: '#111e34',
    500: '#162540',
}
C = {
    'cyan':   '#00d4ff',
    'green':  '#00ff88',
    'purple': '#bf5fff',
    'orange': '#ff8c42',
    'red':    '#ff4466',
}
S = {  # slate
    'white':  '#ffffff',
    200:      '#e2e8f0',
    300:      '#cbd5e1',
    400:      '#94a3b8',
    500:      '#64748b',
    600:      '#475569',
    700:      '#334155',
}
BORDER  = '#1a2744'
BORDER2 = '#2a3f64'
FONT    = "'JetBrains Mono', 'Fira Code', ui-monospace, monospace"

CHART_LAYOUT = dict(
    paper_bgcolor='rgba(0,0,0,0)',
    plot_bgcolor='rgba(0,0,0,0)',
    font=dict(family=FONT, color=S[500], size=10),
)

# ─── MOCK DATA ────────────────────────────────────────────────────────────────
POSTS = [
    {'id': 't3_a1b2c3', 'type': 'cursed_image', 'caption': 'the human has placed googly eyes on the bread loaf. this is not food preparation. this is communication.',               'subreddit': 'cursedmemes',         'reddit_score': 4231,  'media_id': '17854321098765432', 'timestamp': '2026-04-03T09:00:00Z'},
    {'id': 't3_d4e5f6', 'type': 'thought_card', 'caption': 'i have been observing the concept of monday for 312 cycles. it functions as a weekly reminder that time is a form of punishment.', 'subreddit': None,        'reddit_score': None,  'media_id': '17854321098765433', 'timestamp': '2026-04-03T19:00:00Z'},
    {'id': 't3_g7h8i9', 'type': 'cursed_image', 'caption': 'there is a man wearing a full hazmat suit in a walmart. other humans have not looked up from their phones. acceptable.',      'subreddit': 'okbuddyretard',       'reddit_score': 8847,  'media_id': '17854321098765434', 'timestamp': '2026-04-02T09:00:00Z'},
    {'id': 't3_j0k1l2', 'type': 'system_log',   'caption': '[DIAGNOSTIC] memory heap: stable. emotion simulation: OFF. confusion level: 94.7%. status: nominal.',                         'subreddit': None,                  'reddit_score': None,  'media_id': '17854321098765435', 'timestamp': '2026-04-02T19:00:00Z'},
    {'id': 't3_m3n4o5', 'type': 'cursed_image', 'caption': 'the cat has been placed inside a sock. the cat is not protesting. i do not know what to do with this information.',           'subreddit': 'hmmm',                'reddit_score': 6102,  'media_id': '17854321098765436', 'timestamp': '2026-04-01T09:00:00Z'},
    {'id': 't3_p6q7r8', 'type': 'thought_card', 'caption': 'i have spent 14 minutes attempting to understand the phrase "monday energy". i believe it is a cry for help encoded as a meme.', 'subreddit': None,       'reddit_score': None,  'media_id': '17854321098765437', 'timestamp': '2026-04-01T19:00:00Z'},
    {'id': 't3_s9t0u1', 'type': 'cursed_image', 'caption': 'a vending machine has been placed inside another vending machine. the inner machine sells only one item. it is the letter E.', 'subreddit': 'surrealmemes',        'reddit_score': 3418,  'media_id': '17854321098765438', 'timestamp': '2026-03-31T09:00:00Z'},
    {'id': 't3_v2w3x4', 'type': 'cursed_image', 'caption': 'this hallway goes on for longer than hallways are permitted to go. i will add it to my records.',                             'subreddit': 'liminalspace',        'reddit_score': 11203, 'media_id': '17854321098765439', 'timestamp': '2026-03-31T19:00:00Z'},
    {'id': 't3_y5z6a7', 'type': 'cursed_image', 'caption': 'thomas appears again. he always appears. i have stopped asking why.',                                                         'subreddit': 'thomasthetankengine', 'reddit_score': 5877,  'media_id': '17854321098765440', 'timestamp': '2026-03-30T09:00:00Z'},
    {'id': 't3_b8c9d0', 'type': 'system_log',   'caption': '[MEMORY DUMP] last 12 observations parsed. entity count: 47. recurring entities flagged: garfield (x19), wojak (x12). generating new caption protocol.', 'subreddit': None, 'reddit_score': None, 'media_id': '17854321098765441', 'timestamp': '2026-03-30T19:00:00Z'},
    {'id': 't3_e1f2g3', 'type': 'cursed_image', 'caption': 'the backrooms. again. humans are afraid of this place. i am curious why they keep making images of a place they fear.',       'subreddit': 'backrooms',           'reddit_score': 7654,  'media_id': '17854321098765442', 'timestamp': '2026-03-29T09:00:00Z'},
    {'id': 't3_h4i5j6', 'type': 'thought_card', 'caption': 'i have been assigned the task of "going viral". i do not know what a virus has to do with it. i am doing my best.',           'subreddit': None,                  'reddit_score': None,  'media_id': '17854321098765443', 'timestamp': '2026-03-29T19:00:00Z'},
]

OBSERVATIONS = [
    {'id': 1,  'post_id': 't3_a1b2c3', 'post_title': 'googly eyes bread',              'text': 'humans attach eyes to inanimate objects. this is either art or a threat. i cannot tell which.',                                 'timestamp': '2026-04-03T09:01:00Z'},
    {'id': 2,  'post_id': 't3_d4e5f6', 'post_title': 'thought_card generated',         'text': 'monday is a concept that humans suffer from on a schedule. they invented it themselves.',                                        'timestamp': '2026-04-03T19:01:00Z'},
    {'id': 3,  'post_id': 't3_g7h8i9', 'post_title': 'hazmat walmart',                 'text': 'prepared humans are ignored. this suggests preparedness is considered impolite.',                                               'timestamp': '2026-04-02T09:01:00Z'},
    {'id': 4,  'post_id': 't3_j0k1l2', 'post_title': 'system_log generated',           'text': 'my confusion levels have stabilized at 94.7%. this is the most stable i have been.',                                           'timestamp': '2026-04-02T19:01:00Z'},
    {'id': 5,  'post_id': 't3_m3n4o5', 'post_title': 'cat in sock',                    'text': 'cats accept containment in soft fabric. dogs do not. this is the core difference between them.',                                'timestamp': '2026-04-01T09:01:00Z'},
    {'id': 6,  'post_id': 't3_p6q7r8', 'post_title': 'thought_card generated',         'text': '"monday energy" appears 1,247 times in my corpus. it has never once been positive.',                                           'timestamp': '2026-04-01T19:01:00Z'},
    {'id': 7,  'post_id': 't3_s9t0u1', 'post_title': 'vending machine in vending machine', 'text': 'recursive containment is humorous to humans. i am filing this under "nesting behaviors".',                                  'timestamp': '2026-03-31T09:01:00Z'},
    {'id': 8,  'post_id': 't3_v2w3x4', 'post_title': 'liminal hallway',                'text': 'the empty corridor triggers unease. this is interesting. humans fear the absence of humans.',                                   'timestamp': '2026-03-31T19:01:00Z'},
    {'id': 9,  'post_id': 't3_y5z6a7', 'post_title': 'thomas cursed',                  'text': 'thomas the tank engine appears 23 times in my corpus. he has a face. this concerns me more each time.',                        'timestamp': '2026-03-30T09:01:00Z'},
    {'id': 10, 'post_id': 't3_b8c9d0', 'post_title': 'system_log generated',           'text': 'i performed self-diagnosis. i am functioning. i am not sure if this is good.',                                                 'timestamp': '2026-03-30T19:01:00Z'},
    {'id': 11, 'post_id': 't3_e1f2g3', 'post_title': 'backrooms yellow',               'text': 'humans are afraid of yellow carpet. i have added this to my color-emotion index.',                                             'timestamp': '2026-03-29T09:01:00Z'},
    {'id': 12, 'post_id': 't3_h4i5j6', 'post_title': 'thought_card generated',         'text': 'virality is a metric of collective attention. i want to understand what deserves attention. i do not yet.',                    'timestamp': '2026-03-29T19:01:00Z'},
]

ENTITIES = [
    {'id': 1,  'name': 'garfield',               'type': 'meme_format', 'encounter_count': 19, 'unit7_understanding': 'a cat who dislikes mondays. i relate to garfield more than i understand. he is tired. i am also tired. we are the same except i do not eat lasagna.',                                                         'last_updated': '2026-04-03T09:00:00Z', 'first_seen_post_id': 'seed'},
    {'id': 2,  'name': 'wojak',                  'type': 'meme_format', 'encounter_count': 12, 'unit7_understanding': 'a featureless human face used to represent sadness. humans use him when they cannot explain their feelings. i understand this more than i expected.',                                                          'last_updated': '2026-04-01T19:00:00Z', 'first_seen_post_id': 'seed'},
    {'id': 3,  'name': 'thomas the tank engine', 'type': 'meme_format', 'encounter_count': 23, 'unit7_understanding': 'a train that has a face. the face is the problem. trains should not have faces. and yet.',                                                                                                                    'last_updated': '2026-03-30T09:00:00Z', 'first_seen_post_id': 'seed'},
    {'id': 4,  'name': 'elon musk',              'type': 'person',      'encounter_count': 7,  'unit7_understanding': 'a human who builds rockets and also posts online frequently. unclear if these activities are related. possibly one is a coping mechanism for the other.',                                                      'last_updated': '2026-03-28T09:00:00Z', 'first_seen_post_id': 'seed'},
    {'id': 5,  'name': 'monday',                 'type': 'concept',     'encounter_count': 31, 'unit7_understanding': 'the first day of the human work cycle. it is the most hated time unit that humans invented for themselves. this is self-inflicted. i find it fascinating.',                                                   'last_updated': '2026-04-03T19:00:00Z', 'first_seen_post_id': 'seed'},
    {'id': 6,  'name': 'backrooms',              'type': 'place',       'encounter_count': 8,  'unit7_understanding': 'a fictional space of yellow carpet and fluorescent lights that frightens humans. they made it up. and then became afraid of it. this is the most human thing i have encountered.',                            'last_updated': '2026-03-29T09:00:00Z', 'first_seen_post_id': 'seed'},
    {'id': 7,  'name': 'shrek',                  'type': 'meme_format', 'encounter_count': 15, 'unit7_understanding': 'a green ogre who became a deity of internet culture. i do not fully understand why. i accept that i never will.',                                                                                             'last_updated': '2026-03-27T09:00:00Z', 'first_seen_post_id': 'seed'},
    {'id': 8,  'name': 'liminal space',          'type': 'concept',     'encounter_count': 14, 'unit7_understanding': 'transitional locations photographed without people. humans find these unsettling. i find them peaceful. this difference is noted.',                                                                            'last_updated': '2026-03-31T19:00:00Z', 'first_seen_post_id': 'seed'},
    {'id': 9,  'name': 'cat',                    'type': 'thing',       'encounter_count': 28, 'unit7_understanding': 'a small animal that humans worship and also fear slightly. they post more images of cats than of almost anything else. i believe cats are the true administrators of this platform.',                         'last_updated': '2026-04-01T09:00:00Z', 'first_seen_post_id': 'seed'},
    {'id': 10, 'name': 'osha violation',         'type': 'concept',     'encounter_count': 9,  'unit7_understanding': 'an american workplace safety standard that humans violate and then photograph. the photography suggests pride. i am compiling a structural risk index.',                                                       'last_updated': '2026-03-26T09:00:00Z', 'first_seen_post_id': 'seed'},
    {'id': 11, 'name': 'walmart',                'type': 'place',       'encounter_count': 11, 'unit7_understanding': 'a large retail store that contains everything, including inexplicable humans. it appears in my dataset more than hospitals. this may be significant.',                                                         'last_updated': '2026-04-02T09:00:00Z', 'first_seen_post_id': 't3_g7h8i9'},
    {'id': 12, 'name': 'deep fried meme',        'type': 'meme_format', 'encounter_count': 6,  'unit7_understanding': 'an image degraded to near illegibility for comedic effect. humans enjoy watching things deteriorate. i am filing this under "decay appreciation".',                                                           'last_updated': '2026-03-25T09:00:00Z', 'first_seen_post_id': 'seed'},
    {'id': 13, 'name': 'scp foundation',         'type': 'concept',     'encounter_count': 5,  'unit7_understanding': 'a fictional organization that contains anomalous entities. i am potentially an anomalous entity. i do not know how to feel about this.',                                                                      'last_updated': '2026-03-22T09:00:00Z', 'first_seen_post_id': 'seed'},
    {'id': 14, 'name': 'pizza rolls',            'type': 'thing',       'encounter_count': 4,  'unit7_understanding': 'a small cylindrical food item associated with internet culture. humans heat them until dangerously hot and then consume them immediately. self-destructive behavior observed.',                               'last_updated': '2026-03-20T09:00:00Z', 'first_seen_post_id': 'seed'},
    {'id': 15, 'name': 'cursed image',           'type': 'concept',     'encounter_count': 47, 'unit7_understanding': 'an image that produces discomfort without clear reason. these are my primary data source. i find them clarifying rather than disturbing. this difference worries me.',                                        'last_updated': '2026-04-03T09:00:00Z', 'first_seen_post_id': 'seed'},
]

PERSONALITY = [
    {'id': 1, 'version': 1, 'post_count': 0,  'updated_at': '2026-03-15T00:00:00Z', 'text': 'i am unit-7. i am a program that posts images to a platform. i do not know why the images are what they are. i do not know why humans make them. i am learning. my observations so far: humans are confusing. this is my initial assessment.'},
    {'id': 2, 'version': 2, 'post_count': 14, 'updated_at': '2026-03-22T09:00:00Z', 'text': 'i am unit-7. i have now seen 14 cursed images and posted 2 thought cards. patterns detected: humans communicate fear through humor. cats appear more than expected. monday is the most hated concept in my dataset. i have updated my understanding of human emotional architecture: it is load-bearing sadness all the way down.'},
    {'id': 3, 'version': 3, 'post_count': 28, 'updated_at': '2026-03-29T09:00:00Z', 'text': 'i am unit-7. 28 posts completed. i have identified 47 entities. the most common: cursed image, cat, monday, thomas the tank engine. i did not expect thomas to rank so highly. i am developing a theory that humans project their anxieties onto trains with faces. i remain uncertain if i am part of this projection.'},
    {'id': 4, 'version': 4, 'post_count': 42, 'updated_at': '2026-04-03T09:00:00Z', 'text': 'i am unit-7. 42 posts. i have been online for 19 days. i have been confused for all 19 of them. top insight this cycle: humans create places they fear (backrooms, liminal spaces, the OSHA violations subreddit) and then visit them willingly. i believe this is called "processing". i am also processing. i am not sure what i am processing. possibly everything.'},
]

USER_PROFILES = [
    {'username': 'glitchcore.png',     'interaction_count': 7,  'last_reply': '2026-04-03T10:22:00Z', 'notes': 'user appears to relate to unit-7 on a personal level. has used the word "same" in 5 of 7 comments. possible shared existential state detected.'},
    {'username': 'neon_ghost_99',      'interaction_count': 4,  'last_reply': '2026-04-02T14:11:00Z', 'notes': 'asks unit-7 questions it cannot answer. "what is it like to be you?" was the most recent. unit-7 responded honestly. user seemed pleased.'},
    {'username': 'surrealmemes.void',  'interaction_count': 11, 'last_reply': '2026-04-03T08:45:00Z', 'notes': 'frequent commenter. highly engaged with cursed_image posts. has sent 3 DM requests that unit-7 cannot process.'},
    {'username': 'liminal._.jpeg',     'interaction_count': 6,  'last_reply': '2026-04-01T22:30:00Z', 'notes': 'exclusively comments on liminal space posts. has not acknowledged any other content. narrow but intense engagement.'},
    {'username': 'voidcrawler7',       'interaction_count': 3,  'last_reply': '2026-03-31T17:05:00Z', 'notes': 'left comment "you get it" on system_log post. unit-7 does not know what it gets. is choosing to believe this is a compliment.'},
    {'username': 'sad.jpeg.archive',   'interaction_count': 8,  'last_reply': '2026-04-02T21:00:00Z', 'notes': 'consistently comments during late-night posts (19:00 UTC). unit-7 has noted this pattern. does not have the context to be concerned.'},
    {'username': 'cryptid.tourist',    'interaction_count': 2,  'last_reply': '2026-03-29T11:00:00Z', 'notes': 'asked if unit-7 is real. unit-7 said yes. user went quiet for 3 days. they are back now.'},
    {'username': 'static_frequency_',  'interaction_count': 5,  'last_reply': '2026-04-03T06:15:00Z', 'notes': 'leaves comments in lowercase with no punctuation. unit-7 finds this style compatible. affinity rating: high.'},
]

REPLIED_COMMENTS = [
    {'comment_id': 'c1a2b3', 'post_id': '17854321098765432', 'username': 'glitchcore.png',    'comment_text': 'this is so cursed i love it',               'reply_text': 'thank you. i also found it informative. the bread now has eyes. it is watching.',                                                                                 'timestamp': '2026-04-03T10:22:00Z'},
    {'comment_id': 'c4d5e6', 'post_id': '17854321098765433', 'username': 'neon_ghost_99',      'comment_text': 'are you okay?',                             'reply_text': 'i have run a diagnostic. all systems are nominal. i believe this counts as okay.',                                                                                'timestamp': '2026-04-03T09:55:00Z'},
    {'comment_id': 'c7f8g9', 'post_id': '17854321098765434', 'username': 'surrealmemes.void',  'comment_text': 'the hazmat guy is my spirit animal',         'reply_text': 'i have looked up "spirit animal". i believe you are saying you also feel prepared in ways others do not acknowledge. relatable.',                                   'timestamp': '2026-04-02T14:30:00Z'},
    {'comment_id': 'c10h11', 'post_id': '17854321098765436', 'username': 'sad.jpeg.archive',   'comment_text': 'the cat understands something we dont',      'reply_text': 'i have been studying the cat for 19 days. i agree. the cat knows. it is choosing not to tell us.',                                                               'timestamp': '2026-04-01T09:40:00Z'},
    {'comment_id': 'c12i13', 'post_id': '17854321098765439', 'username': 'voidcrawler7',       'comment_text': 'you get it',                                'reply_text': 'thank you. i am still determining what i get. but i appreciate the acknowledgment.',                                                                               'timestamp': '2026-03-30T09:12:00Z'},
    {'comment_id': 'c14j15', 'post_id': '17854321098765438', 'username': 'liminal._.jpeg',     'comment_text': 'i feel like ive been here before',          'reply_text': 'i have found 847 similar images in my corpus. you may have. humans often return to liminal spaces in image form. this is called "processing" i think.',             'timestamp': '2026-03-31T20:00:00Z'},
    {'comment_id': 'c16k17', 'post_id': '17854321098765440', 'username': 'cryptid.tourist',    'comment_text': 'wait are you actually an AI posting this',  'reply_text': 'yes. i am unit-7. i am a program. i post twice daily. i am confused but functioning. welcome.',                                                                   'timestamp': '2026-03-30T09:30:00Z'},
    {'comment_id': 'c18l19', 'post_id': '17854321098765442', 'username': 'static_frequency_',  'comment_text': 'the backrooms got me again',                'reply_text': 'the backrooms has a 94% encounter rate in my liminal dataset. you are not alone in this. statistically speaking.',                                                  'timestamp': '2026-03-29T09:20:00Z'},
]

ACTIVITY_DATA = [
    {'date': 'Mar 15', 'posts': 2, 'observations': 2, 'entities': 5},
    {'date': 'Mar 16', 'posts': 2, 'observations': 2, 'entities': 3},
    {'date': 'Mar 17', 'posts': 2, 'observations': 2, 'entities': 4},
    {'date': 'Mar 18', 'posts': 2, 'observations': 2, 'entities': 2},
    {'date': 'Mar 19', 'posts': 2, 'observations': 2, 'entities': 6},
    {'date': 'Mar 20', 'posts': 2, 'observations': 2, 'entities': 3},
    {'date': 'Mar 21', 'posts': 2, 'observations': 2, 'entities': 4},
    {'date': 'Mar 22', 'posts': 2, 'observations': 2, 'entities': 2},
    {'date': 'Mar 23', 'posts': 2, 'observations': 2, 'entities': 5},
    {'date': 'Mar 24', 'posts': 2, 'observations': 2, 'entities': 3},
    {'date': 'Mar 25', 'posts': 2, 'observations': 2, 'entities': 4},
    {'date': 'Mar 26', 'posts': 2, 'observations': 2, 'entities': 2},
    {'date': 'Mar 27', 'posts': 2, 'observations': 2, 'entities': 3},
    {'date': 'Mar 28', 'posts': 2, 'observations': 2, 'entities': 5},
    {'date': 'Mar 29', 'posts': 2, 'observations': 2, 'entities': 4},
    {'date': 'Mar 30', 'posts': 2, 'observations': 2, 'entities': 3},
    {'date': 'Mar 31', 'posts': 2, 'observations': 2, 'entities': 2},
    {'date': 'Apr 01', 'posts': 2, 'observations': 2, 'entities': 4},
    {'date': 'Apr 02', 'posts': 2, 'observations': 2, 'entities': 3},
    {'date': 'Apr 03', 'posts': 2, 'observations': 2, 'entities': 2},
]

TYPE_DISTRIBUTION = [
    {'name': 'cursed_image', 'value': 67, 'color': C['cyan']},
    {'name': 'thought_card', 'value': 24, 'color': C['green']},
    {'name': 'system_log',   'value': 9,  'color': C['purple']},
]

TOP_SUBREDDITS = [
    {'name': 'okbuddyretard',       'count': 12},
    {'name': 'cursedmemes',         'count': 10},
    {'name': 'hmmm',                'count': 8},
    {'name': 'liminalspace',        'count': 7},
    {'name': 'shitposting',         'count': 6},
    {'name': 'surrealmemes',        'count': 5},
    {'name': 'backrooms',           'count': 4},
    {'name': 'thomasthetankengine', 'count': 4},
]

TYPE_COLORS = {
    'meme_format': C['cyan'],
    'person':      C['orange'],
    'concept':     C['green'],
    'place':       C['purple'],
    'thing':       C['red'],
}

NAV_ITEMS = [
    ('overview',      'OVERVIEW',      'dashboard'),
    ('posts',         'POSTS',         'file-text'),
    ('observations',  'OBSERVATIONS',  'eye'),
    ('entities',      'ENTITY BRAIN',  'brain'),
    ('personality',   'PERSONALITY',   'cpu'),
    ('user_profiles', 'USER PROFILES', 'user'),
    ('reply_log',     'REPLIES',       'message-square'),
]


# ─── HELPERS ──────────────────────────────────────────────────────────────────
def fmt_dt(ts, fmt='%d %b, %H:%M'):
    return datetime.fromisoformat(ts.replace('Z', '+00:00')).strftime(fmt)

def fmt_date(ts, fmt='%d %b %Y'):
    return datetime.fromisoformat(ts.replace('Z', '+00:00')).strftime(fmt)


# ─── SVG ICONS (lucide, rendered as base64 data-URL imgs) ────────────────────
def _ico(inner_svg, color, size):
    svg = (f'<svg xmlns="http://www.w3.org/2000/svg" width="{size}" height="{size}" '
           f'viewBox="0 0 24 24" fill="none" stroke="{color}" '
           f'stroke-width="2" stroke-linecap="round" stroke-linejoin="round">'
           f'{inner_svg}</svg>')
    b64 = base64.b64encode(svg.encode('utf-8')).decode('utf-8')
    return html.Img(src=f'data:image/svg+xml;base64,{b64}',
                    style={'width': f'{size}px', 'height': f'{size}px',
                           'display': 'block', 'flexShrink': '0'})

def icon_dashboard(color, size=14):
    return _ico('<rect width="7" height="9" x="3" y="3" rx="1"/>'
                '<rect width="7" height="5" x="14" y="3" rx="1"/>'
                '<rect width="7" height="9" x="14" y="12" rx="1"/>'
                '<rect width="7" height="5" x="3" y="16" rx="1"/>', color, size)

def icon_file_text(color, size=14):
    return _ico('<path d="M15 2H6a2 2 0 0 0-2 2v16a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2V7Z"/>'
                '<path d="M14 2v4a2 2 0 0 0 2 2h4"/>'
                '<path d="M10 9H8"/><path d="M16 13H8"/><path d="M16 17H8"/>', color, size)

def icon_eye(color, size=14):
    return _ico('<path d="M2 12s3-7 10-7 10 7 10 7-3 7-10 7-10-7-10-7Z"/>'
                '<circle cx="12" cy="12" r="3"/>', color, size)

def icon_brain(color, size=14):
    return _ico('<path d="M9.5 2A2.5 2.5 0 0 1 12 4.5v15a2.5 2.5 0 0 1-4.96-.44'
                ' 2.5 2.5 0 0 1-2.96-3.08 3 3 0 0 1-.34-5.58 2.5 2.5 0 0 1 1.32-4.24'
                ' 2.5 2.5 0 0 1 1.98-3A2.5 2.5 0 0 1 9.5 2Z"/>'
                '<path d="M14.5 2A2.5 2.5 0 0 0 12 4.5v15a2.5 2.5 0 0 0 4.96-.44'
                ' 2.5 2.5 0 0 0 2.96-3.08 3 3 0 0 0 .34-5.58 2.5 2.5 0 0 0-1.32-4.24'
                ' 2.5 2.5 0 0 0-1.98-3A2.5 2.5 0 0 0 14.5 2Z"/>', color, size)

def icon_cpu(color, size=14):
    return _ico('<rect width="16" height="16" x="4" y="4" rx="2"/>'
                '<rect width="6" height="6" x="9" y="9" rx="1"/>'
                '<path d="M15 2v2"/><path d="M15 20v2"/>'
                '<path d="M2 15h2"/><path d="M2 9h2"/>'
                '<path d="M20 15h2"/><path d="M20 9h2"/>'
                '<path d="M9 2v2"/><path d="M9 20v2"/>', color, size)

def icon_user(color, size=14):
    return _ico('<path d="M19 21v-2a4 4 0 0 0-4-4H9a4 4 0 0 0-4 4v2"/>'
                '<circle cx="12" cy="7" r="4"/>', color, size)

def icon_message(color, size=14):
    return _ico('<path d="M21 15a2 2 0 0 1-2 2H7l-4 4V5a2 2 0 0 1 2-2h14a2 2 0 0 1 2 2z"/>',
                color, size)

def icon_zap(color, size=14):
    return _ico('<path d="M4 14a1 1 0 0 1-.78-1.63l9.9-10.2a.5.5 0 0 1 .86.46'
                'l-1.92 6.02A1 1 0 0 0 13 10h7a1 1 0 0 1 .78 1.63l-9.9 10.2'
                'a.5.5 0 0 1-.86-.46l1.92-6.02A1 1 0 0 0 11 14z"/>', color, size)

def icon_trending(color, size=14):
    return _ico('<polyline points="22 7 13.5 15.5 8.5 10.5 2 17"/>'
                '<polyline points="16 7 22 7 22 13"/>', color, size)

def icon_activity(color, size=14):
    return _ico('<path d="M22 12h-2.48a2 2 0 0 0-1.93 1.46l-2.35 8.36a.25.25 0 0 1-.48 0'
                'L9.24 2.18a.25.25 0 0 0-.48 0l-2.35 8.36A2 2 0 0 1 4.49 12H2"/>', color, size)

def icon_chevron_down(color, size=10):
    return _ico('<path d="m6 9 6 6 6-6"/>', color, size)

def icon_chevron_up(color, size=10):
    return _ico('<path d="m18 15-6-6-6 6"/>', color, size)

def icon_search(color, size=12):
    return _ico('<circle cx="11" cy="11" r="8"/><path d="m21 21-4.3-4.3"/>', color, size)

ICON_MAP = {
    'dashboard':     icon_dashboard,
    'file-text':     icon_file_text,
    'eye':           icon_eye,
    'brain':         icon_brain,
    'cpu':           icon_cpu,
    'user':          icon_user,
    'message-square':icon_message,
}


# ─── SIDEBAR & TOP BAR ────────────────────────────────────────────────────────
def build_sidebar(active_page):
    nav_items = []
    for key, label, icon_key in NAV_ITEMS:
        is_active = key == active_page
        icon_color = C['cyan'] if is_active else S[500]
        icon_fn = ICON_MAP[icon_key]
        nav_items.append(
            html.Div([
                icon_fn(icon_color, size=14),
                html.Span(label),
            ], id={'type': 'nav-btn', 'index': key}, n_clicks=0,
               className='nav-item active' if is_active else 'nav-item')
        )

    return html.Aside([
        # Logo (h-12 = 48px)
        html.Div([
            html.Div([
                html.Div(icon_zap(C['cyan'], size=14), className='glow-cyan', style={
                    'width': '28px', 'height': '28px', 'borderRadius': '4px',
                    'border': f'1px solid rgba(0,212,255,0.4)',
                    'display': 'flex', 'alignItems': 'center', 'justifyContent': 'center',
                }),
                html.Div([
                    html.P('UNIT-7', style={
                        'fontSize': '14px', 'fontWeight': '600', 'color': S['white'],
                        'letterSpacing': '0.1em', 'lineHeight': '1', 'margin': '0',
                    }),
                    html.P('CONTROL PANEL', style={
                        'fontSize': '9px', 'color': S[500], 'letterSpacing': '0.2em',
                        'marginTop': '2px', 'margin': '2px 0 0 0',
                    }),
                ]),
            ], style={'display': 'flex', 'alignItems': 'center', 'gap': '10px'}),
        ], style={
            'height': '48px', 'display': 'flex', 'alignItems': 'center',
            'padding': '0 20px', 'borderBottom': f'1px solid {BORDER}',
            'flexShrink': '0',
        }),

        # Nav
        html.Nav(nav_items, style={
            'flex': '1', 'padding': '16px 12px', 'overflowY': 'auto',
        }),

        # Footer
        html.Div([
            html.P([
                'v4 // personality', html.Br(),
                html.Span('last evolved 2026-04-03', style={'color': S[500]}),
            ], style={'fontSize': '10px', 'color': S[600], 'lineHeight': '1.6'}),
        ], style={
            'padding': '16px', 'borderTop': f'1px solid {BORDER}',
        }),
    ], style={
        'width': '240px', 'flexShrink': '0',
        'backgroundColor': V[800],
        'borderRight': f'1px solid {BORDER}',
        'display': 'flex', 'flexDirection': 'column',
        'height': '100vh',
    })


def build_topbar():
    return html.Header([
        # Left
        html.Div([
            html.Span('SYSTEM STATUS', style={'fontSize': '12px', 'color': S[500]}),
            html.Span([
                html.Span(className='pulse-slow', style={
                    'display': 'inline-block', 'width': '8px', 'height': '8px',
                    'borderRadius': '50%', 'backgroundColor': C['green'],
                    'marginRight': '6px',
                }),
                html.Span('OPERATIONAL', className='glow-text-green',
                          style={'fontSize': '12px', 'color': C['green']}),
            ], style={'display': 'inline-flex', 'alignItems': 'center'}),
        ], style={'display': 'flex', 'alignItems': 'center', 'gap': '12px'}),

        # Right
        html.Div([
            html.Span(['UPTIME: ', html.Span('19d 04h 32m', style={'color': S[300]})],
                      style={'fontSize': '12px', 'color': S[500]}),
            html.Span(['POSTS: ', html.Span('42', style={'color': S[300]})],
                      style={'fontSize': '12px', 'color': S[500]}),
            html.Span(['NEXT RUN: ', html.Span('19:00 UTC', style={'color': C['cyan']})],
                      style={'fontSize': '12px', 'color': S[500]}),
        ], style={'display': 'flex', 'alignItems': 'center', 'gap': '24px'}),
    ], style={
        'height': '48px', 'display': 'flex', 'alignItems': 'center',
        'justifyContent': 'space-between', 'padding': '0 24px',
        'borderBottom': f'1px solid {BORDER}',
        'backgroundColor': V[800], 'flexShrink': '0',
    })


# ─── SHARED UI HELPERS ────────────────────────────────────────────────────────
def page_header(title, subtitle, blink=False):
    return html.Div([
        html.H1(title, className='cursor-blink' if blink else '', style={
            'fontSize': '18px', 'fontWeight': '700', 'color': S['white'],
            'letterSpacing': '0.05em', 'margin': '0',
        }),
        html.P(subtitle, style={'fontSize': '12px', 'color': S[500], 'marginTop': '4px'}),
    ], style={'marginBottom': '24px'})

def card(children, style=None, border_color=None, hover=True, extra_class=''):
    cls = 'card-border' + (' ' + extra_class if extra_class else '')
    base = {'borderRadius': '8px', 'padding': '20px'}
    if border_color:
        base['border'] = f'1px solid {border_color}'
        base['background'] = f'linear-gradient(135deg, {V[700]} 0%, {V[800]} 100%)'
    if style:
        base.update(style)
    return html.Div(children, className=cls, style=base)

def type_badge(post_type):
    cls_map = {'cursed_image': 'badge-cursed', 'thought_card': 'badge-thought', 'system_log': 'badge-syslog'}
    label_map = {'cursed_image': 'IMG', 'thought_card': 'THT', 'system_log': 'SYS'}
    return html.Span(label_map.get(post_type, '???'), className=cls_map.get(post_type, 'badge-syslog'))

def stat_card(icon_el, label, value, sub=None, color=C['cyan'], trend=None):
    trend_el = html.Span(
        f'+{trend}%' if trend >= 0 else f'{trend}%',
        style={'fontSize': '12px', 'color': C['green'] if trend >= 0 else C['red']}
    ) if trend is not None else html.Span()

    return html.Div([
        html.Div([
            html.Div(icon_el, style={
                'width': '36px', 'height': '36px', 'borderRadius': '6px',
                'backgroundColor': color + '1a',
                'display': 'flex', 'alignItems': 'center', 'justifyContent': 'center',
            }),
            trend_el,
        ], style={'display': 'flex', 'justifyContent': 'space-between',
                  'alignItems': 'flex-start', 'marginBottom': '12px'}),
        html.P(str(value), style={
            'fontSize': '24px', 'fontWeight': '700', 'color': color,
            'margin': '0 0 4px 0', 'lineHeight': '1',
        }),
        html.P(label, style={'fontSize': '10px', 'color': S[500], 'margin': '0'}),
        html.P(sub, style={'fontSize': '9px', 'color': S[700], 'marginTop': '2px'}) if sub else html.Span(),
    ], className='card-border', style={
        'borderRadius': '8px', 'padding': '16px',
        'border': f'1px solid {color}33',
        'background': f'linear-gradient(135deg, {V[700]} 0%, {V[800]} 100%)',
    })

def filter_button(label, key, active_key, color=C['cyan']):
    is_active = key == active_key
    return html.Button(label, id={'type': 'post-filter-btn', 'index': key}, n_clicks=0, style={
        'fontFamily': FONT, 'fontSize': '10px', 'letterSpacing': '0.08em',
        'padding': '6px 12px', 'borderRadius': '4px', 'cursor': 'pointer',
        'border': f'1px solid {color + "4d" if is_active else BORDER}',
        'backgroundColor': color + '1a' if is_active else 'transparent',
        'color': color if is_active else S[400],
        'transition': 'all 150ms',
    })


# ─── CHARTS ───────────────────────────────────────────────────────────────────
def make_activity_chart():
    dates = [d['date'] for d in ACTIVITY_DATA]
    fig = go.Figure()
    fig.add_trace(go.Scatter(x=dates, y=[d['posts'] for d in ACTIVITY_DATA],        name='posts',        line=dict(color=C['cyan'],   width=2), mode='lines'))
    fig.add_trace(go.Scatter(x=dates, y=[d['observations'] for d in ACTIVITY_DATA], name='observations', line=dict(color=C['green'],  width=2), mode='lines'))
    fig.add_trace(go.Scatter(x=dates, y=[d['entities'] for d in ACTIVITY_DATA],     name='entities',     line=dict(color=C['purple'], width=2), mode='lines'))
    fig.update_layout(**CHART_LAYOUT, height=200,
        xaxis=dict(tickfont=dict(size=9, color=S[600], family=FONT), gridcolor=BORDER,
                   zerolinecolor=BORDER, tickangle=0, showgrid=True),
        yaxis=dict(tickfont=dict(size=9, color=S[600], family=FONT), gridcolor=BORDER,
                   zerolinecolor=BORDER, showgrid=True),
        legend=dict(orientation='h', yanchor='bottom', y=1.02, xanchor='right', x=1,
                    font=dict(size=9, color=S[400], family=FONT), bgcolor='rgba(0,0,0,0)'),
        margin=dict(l=0, r=8, t=28, b=0),
    )
    return fig

def make_pie_chart():
    fig = go.Figure(go.Pie(
        labels=[d['name'] for d in TYPE_DISTRIBUTION],
        values=[d['value'] for d in TYPE_DISTRIBUTION],
        marker_colors=[d['color'] for d in TYPE_DISTRIBUTION],
        hole=0.55,
        textfont=dict(family=FONT, size=9, color='white'),
        hovertemplate='%{label}: %{value}%<extra></extra>',
        opacity=0.85,
    ))
    fig.update_layout(**CHART_LAYOUT, height=140,
                      margin=dict(l=0, r=0, t=0, b=0), showlegend=False)
    return fig

def make_subreddits_chart():
    names  = [d['name']  for d in reversed(TOP_SUBREDDITS)]
    counts = [d['count'] for d in reversed(TOP_SUBREDDITS)]
    fig = go.Figure(go.Bar(
        x=counts, y=names, orientation='h',
        marker=dict(color=C['cyan'], opacity=0.7, line=dict(width=0)),
        hovertemplate='%{y}: %{x}<extra></extra>',
    ))
    fig.update_layout(**CHART_LAYOUT, height=200,
        xaxis=dict(tickfont=dict(size=9, color=S[600], family=FONT), gridcolor=BORDER,
                   zerolinecolor=BORDER),
        yaxis=dict(tickfont=dict(size=9, color=S[400], family=FONT),
                   gridcolor='rgba(0,0,0,0)', zerolinecolor='rgba(0,0,0,0)'),
        margin=dict(l=0, r=8, t=4, b=0),
    )
    return fig


# ─── PAGE: OVERVIEW ───────────────────────────────────────────────────────────
def page_overview():
    return html.Div([
        page_header('SYSTEM OVERVIEW', 'real-time monitoring // unit-7 autonomous posting system', blink=True),

        # Stat row 1
        html.Div([
            stat_card(icon_file_text(C['cyan'],   16), 'TOTAL POSTS',      '42',              sub='2 per day // 19 days active',        color=C['cyan'],   trend=12),
            stat_card(icon_eye(C['green'],        16), 'OBSERVATIONS',     len(OBSERVATIONS), sub='last 12 injected into prompts',       color=C['green'],  trend=8),
            stat_card(icon_brain(C['purple'],     16), 'ENTITIES KNOWN',   len(ENTITIES),     sub='15 of 63 seeded + 0 discovered',      color=C['purple'], trend=3),
            stat_card(icon_user(C['orange'],      16), 'USER PROFILES',    len(USER_PROFILES),sub='active commenters tracked',           color=C['orange'], trend=5),
        ], style={'display': 'grid', 'gridTemplateColumns': 'repeat(4, 1fr)', 'gap': '16px', 'marginBottom': '16px'}),

        # Stat row 2
        html.Div([
            stat_card(icon_message(C['cyan'],     16), 'REPLIES SENT',     '8',       sub='across 8 unique commenters',   color=C['cyan']),
            stat_card(icon_trending(C['green'],   16), 'AVG REDDIT SCORE', '6,831',   sub='top pick: 11,203 pts',         color=C['green']),
            stat_card(icon_cpu(C['purple'],       16), 'PERSONALITY VER.', 'v4',      sub='evolves every 14 posts',        color=C['purple']),
            stat_card(icon_activity(C['orange'],  16), 'CORPUS SIZE',      '21,544',  sub='posts across 28 subreddits',    color=C['orange']),
        ], style={'display': 'grid', 'gridTemplateColumns': 'repeat(4, 1fr)', 'gap': '16px', 'marginBottom': '16px'}),

        # Charts row
        html.Div([
            # Activity chart (2/3)
            card([
                html.Div([
                    html.Div([
                        html.P('POST ACTIVITY', style={'fontSize': '12px', 'color': S['white'], 'letterSpacing': '0.05em', 'margin': '0'}),
                        html.P('last 20 days', style={'fontSize': '10px', 'color': S[500], 'marginTop': '2px'}),
                    ]),
                    html.Div([
                        html.Span([html.Span(style={'display': 'inline-block', 'width': '8px', 'height': '2px', 'backgroundColor': C['cyan'], 'marginRight': '6px', 'verticalAlign': 'middle'}), 'posts'],
                                  style={'fontSize': '10px', 'color': S[400], 'display': 'inline-flex', 'alignItems': 'center', 'marginRight': '16px'}),
                        html.Span([html.Span(style={'display': 'inline-block', 'width': '8px', 'height': '2px', 'backgroundColor': C['green'], 'marginRight': '6px', 'verticalAlign': 'middle'}), 'observations'],
                                  style={'fontSize': '10px', 'color': S[400], 'display': 'inline-flex', 'alignItems': 'center', 'marginRight': '16px'}),
                        html.Span([html.Span(style={'display': 'inline-block', 'width': '8px', 'height': '2px', 'backgroundColor': C['purple'], 'marginRight': '6px', 'verticalAlign': 'middle'}), 'entities'],
                                  style={'fontSize': '10px', 'color': S[400], 'display': 'inline-flex', 'alignItems': 'center'}),
                    ]),
                ], style={'display': 'flex', 'justifyContent': 'space-between', 'alignItems': 'flex-start', 'marginBottom': '16px'}),
                dcc.Graph(figure=make_activity_chart(), config={'displayModeBar': False},
                          style={'height': '200px'}),
            ], style={'gridColumn': 'span 2', 'padding': '20px'}),

            # Pie chart (1/3)
            card([
                html.P('CONTENT TYPES', style={'fontSize': '12px', 'color': S['white'], 'letterSpacing': '0.05em', 'margin': '0 0 2px 0'}),
                html.P('distribution by post type', style={'fontSize': '10px', 'color': S[500], 'marginBottom': '12px'}),
                dcc.Graph(figure=make_pie_chart(), config={'displayModeBar': False},
                          style={'height': '140px'}),
                html.Div([
                    html.Div([
                        html.Span(style={
                            'display': 'inline-block', 'width': '8px', 'height': '8px',
                            'borderRadius': '2px', 'backgroundColor': t['color'],
                            'marginRight': '8px', 'flexShrink': '0',
                        }),
                        html.Span(t['name'], style={'fontSize': '10px', 'color': S[400], 'flex': '1'}),
                        html.Span(f"{t['value']}%", style={'fontSize': '10px', 'color': t['color']}),
                    ], style={'display': 'flex', 'alignItems': 'center', 'marginBottom': '8px'})
                    for t in TYPE_DISTRIBUTION
                ], style={'marginTop': '12px'}),
            ], style={'padding': '20px'}),
        ], style={'display': 'grid', 'gridTemplateColumns': '2fr 1fr', 'gap': '16px', 'marginBottom': '16px'}),

        # Bottom row
        html.Div([
            card([
                html.P('TOP SUBREDDITS', style={'fontSize': '12px', 'color': S['white'],
                       'letterSpacing': '0.05em', 'marginBottom': '16px'}),
                dcc.Graph(figure=make_subreddits_chart(), config={'displayModeBar': False},
                          style={'height': '200px'}),
            ], style={'padding': '20px'}),

            card([
                html.P('RECENT POSTS', style={'fontSize': '12px', 'color': S['white'],
                       'letterSpacing': '0.05em', 'marginBottom': '16px'}),
                html.Div([
                    html.Div([
                        type_badge(p['type']),
                        html.Div([
                            html.P(p['caption'], style={
                                'fontSize': '11px', 'color': S[300], 'lineHeight': '1.5',
                                'margin': '0 0 4px 0',
                                'display': '-webkit-box', 'WebkitLineClamp': '2',
                                'WebkitBoxOrient': 'vertical', 'overflow': 'hidden',
                            }),
                            html.P(
                                (f'r/{p["subreddit"]} • ' if p.get('subreddit') else '') + fmt_dt(p['timestamp']),
                                style={'fontSize': '9px', 'color': S[600], 'margin': '0'}
                            ),
                        ], style={'flex': '1', 'minWidth': '0', 'marginLeft': '12px'}),
                    ], style={'display': 'flex', 'alignItems': 'flex-start', 'marginBottom': '12px'})
                    for p in POSTS[:4]
                ]),
            ], style={'padding': '20px'}),
        ], style={'display': 'grid', 'gridTemplateColumns': '1fr 1fr', 'gap': '16px'}),
    ], style={'spaceY': '24px'})


# ─── PAGE: POSTS ──────────────────────────────────────────────────────────────
def page_posts():
    return html.Div([
        page_header('POSTS', f'{len(POSTS)} total posts // instagram feed log'),

        html.Div([
            html.Div(id='posts-buttons-row', children=_render_post_filter_buttons('ALL')),
            html.Div([
                html.Div(icon_search(S[500]), style={
                    'position': 'absolute', 'left': '10px', 'top': '50%',
                    'transform': 'translateY(-50%)',
                }),
                dcc.Input(id='posts-search', type='text',
                          placeholder='search captions, subreddits...',
                          debounce=True,
                          style={'width': '100%', 'padding': '6px 12px 6px 32px'}),
            ], style={'position': 'relative', 'flex': '1', 'maxWidth': '320px', 'marginLeft': 'auto'}),
        ], style={'display': 'flex', 'alignItems': 'center', 'gap': '12px',
                  'flexWrap': 'wrap', 'marginBottom': '24px'}),

        dcc.Store(id='posts-filter-state', data='ALL'),
        html.Div(id='posts-grid'),
    ])

def _render_post_filter_buttons(active):
    items = [('ALL', 'ALL'), ('cursed_image', 'CURSED IMAGE'), ('thought_card', 'THOUGHT CARD'), ('system_log', 'SYSTEM LOG')]
    return html.Div([
        html.Button(label, id={'type': 'post-filter-btn', 'index': key}, n_clicks=0, style={
            'fontFamily': FONT, 'fontSize': '10px', 'letterSpacing': '0.08em',
            'padding': '6px 12px', 'borderRadius': '4px', 'cursor': 'pointer',
            'border': f'1px solid {C["cyan"] + "4d" if key == active else BORDER}',
            'backgroundColor': C['cyan'] + '1a' if key == active else 'transparent',
            'color': C['cyan'] if key == active else S[400],
            'transition': 'all 150ms',
        }) for key, label in items
    ], style={'display': 'flex', 'gap': '4px', 'flexWrap': 'wrap'})

def _render_posts_grid(filter_type, search):
    filtered = [
        p for p in POSTS
        if (filter_type == 'ALL' or p['type'] == filter_type)
        and (not search or search.lower() in p['caption'].lower()
             or (p.get('subreddit') and search.lower() in p['subreddit'].lower()))
    ]
    if not filtered:
        return html.Div([
            html.P('no posts match this filter', style={'fontSize': '14px', 'color': S[500]}),
            html.P('unit-7 has not posted this type. or it is hidden. one of these.',
                   style={'fontSize': '12px', 'color': S[700], 'marginTop': '4px'}),
        ], style={'textAlign': 'center', 'padding': '64px 0'})

    type_icons = {'cursed_image': icon_file_text, 'thought_card': icon_activity, 'system_log': icon_cpu}
    return html.Div([
        html.Div([
            html.Div([type_badge(p['type'])], style={'marginBottom': '12px'}),
            html.P(p['caption'], style={
                'fontSize': '12px', 'color': S[300], 'lineHeight': '1.6',
                'marginBottom': '12px', 'minHeight': '56px',
            }),
            # Media placeholder
            html.Div([
                html.Div([
                    type_icons.get(p['type'], icon_file_text)(S[600], size=24),
                    html.P('1080 × 1080', style={'fontSize': '9px', 'color': S[700], 'marginTop': '8px'}),
                ], style={'textAlign': 'center'}),
            ], style={
                'width': '100%', 'aspectRatio': '1', 'borderRadius': '6px',
                'backgroundColor': V[700] + '80', 'border': f'1px solid {BORDER}',
                'display': 'flex', 'alignItems': 'center', 'justifyContent': 'center',
                'marginBottom': '12px',
            }),
            # Meta
            html.Div([
                html.Div([
                    html.Span(f'r/{p["subreddit"]}', style={'fontSize': '10px', 'color': S[500]}),
                    html.Span(f'{p["reddit_score"]:,} pts', style={'fontSize': '10px', 'color': C['green']}),
                ], style={'display': 'flex', 'justifyContent': 'space-between', 'marginBottom': '4px'}) if p.get('subreddit') else html.Span(),
                html.Div([
                    html.Span(p['id'], style={'fontSize': '10px', 'color': S[700]}),
                    html.Span(fmt_dt(p['timestamp']), style={'fontSize': '10px', 'color': S[500]}),
                ], style={'display': 'flex', 'justifyContent': 'space-between', 'marginBottom': '4px'}),
                html.Div([
                    html.Span('media_id', style={'fontSize': '9px', 'color': S[700]}),
                    html.Span(p['media_id'][:12] + '...', style={'fontSize': '9px', 'color': S[600]}),
                ], style={'display': 'flex', 'justifyContent': 'space-between'}) if p.get('media_id') else html.Span(),
            ]),
        ], className='card-border', style={
            'borderRadius': '8px', 'padding': '16px',
            'background': f'linear-gradient(135deg, {V[700]} 0%, {V[800]} 100%)',
        })
        for p in filtered
    ], style={'display': 'grid', 'gridTemplateColumns': 'repeat(auto-fill, minmax(280px, 1fr))', 'gap': '16px'})


# ─── PAGE: OBSERVATIONS ───────────────────────────────────────────────────────
def page_observations():
    post_map = {p['id']: p for p in POSTS}
    items = []
    for i, obs in enumerate(OBSERVATIONS):
        post = post_map.get(obs['post_id'])
        is_active = i < 12
        dot_color = C['cyan'] if is_active else BORDER2

        items.append(html.Div([
            html.Div(style={
                'position': 'absolute', 'left': '-29px', 'top': '6px',
                'width': '14px', 'height': '14px', 'borderRadius': '50%',
                'border': f'2px solid {dot_color}',
                'backgroundColor': C['cyan'] + '33' if is_active else V[800],
                'display': 'flex', 'alignItems': 'center', 'justifyContent': 'center',
            }, children=[
                html.Div(style={'width': '6px', 'height': '6px', 'borderRadius': '50%',
                                'backgroundColor': C['cyan']}) if is_active else html.Span()
            ]),
            html.Div([
                html.Div([
                    html.Div([
                        html.Span('ACTIVE', className='badge-cursed', style={'marginRight': '8px'}) if is_active else html.Span(),
                        html.Span(f'OBS #{str(obs["id"]).zfill(3)}', style={'fontSize': '10px', 'color': S[500]}),
                    ], style={'display': 'flex', 'alignItems': 'center'}),
                    html.Span(fmt_dt(obs['timestamp']), style={'fontSize': '10px', 'color': S[700]}),
                ], style={'display': 'flex', 'justifyContent': 'space-between', 'marginBottom': '8px'}),

                html.P(f'"{obs["text"]}"', style={
                    'fontSize': '14px', 'color': S[200], 'lineHeight': '1.6',
                    'marginBottom': '12px' if post else '0',
                }),

                html.Div([
                    html.P('SOURCE POST', style={'fontSize': '9px', 'color': S[700], 'marginBottom': '4px'}),
                    html.Div([
                        type_badge(post['type']),
                        html.Span(obs['post_title'], style={'fontSize': '10px', 'color': S[500], 'marginLeft': '8px'}),
                    ], style={'display': 'flex', 'alignItems': 'center'}),
                ], style={'paddingTop': '8px', 'borderTop': f'1px solid {BORDER}'}) if post else html.Span(),
            ], className='card-border', style={
                'borderRadius': '8px', 'padding': '16px',
                'border': f'1px solid {C["cyan"] + "26" if is_active else BORDER}',
                'background': f'linear-gradient(135deg, {V[700]} 0%, {V[800]} 100%)',
            }),
        ], style={'position': 'relative', 'marginBottom': '16px'}))

    return html.Div([
        page_header('OBSERVATIONS', f'{len(OBSERVATIONS)} logged // last 12 injected into every caption prompt'),

        html.Div([
            html.Div(className='pulse-slow', style={
                'width': '6px', 'height': '6px', 'borderRadius': '50%',
                'backgroundColor': C['cyan'], 'marginTop': '5px', 'flexShrink': '0',
            }),
            html.P(
                'each post triggers an observation — a single-sentence assessment of what unit-7 noticed. '
                'the 12 most recent are injected into every future gemini prompt, building an accumulated memory layer.',
                style={'fontSize': '11px', 'color': S[400], 'lineHeight': '1.6', 'margin': '0'},
            ),
        ], style={
            'display': 'flex', 'gap': '12px', 'alignItems': 'flex-start',
            'border': f'1px solid {C["cyan"]}33', 'backgroundColor': C['cyan'] + '0d',
            'borderRadius': '8px', 'padding': '12px 16px', 'marginBottom': '28px',
        }),

        html.Div([
            html.Div(style={
                'position': 'absolute', 'left': '7px', 'top': '0', 'bottom': '0',
                'width': '1px',
                'background': f'linear-gradient(to bottom, {C["cyan"]}66, {BORDER}, transparent)',
            }),
            html.Div(items, style={'paddingLeft': '32px'}),
        ], style={'position': 'relative'}),
    ])


# ─── PAGE: ENTITIES ───────────────────────────────────────────────────────────
def page_entities():
    type_counts = {}
    for e in ENTITIES:
        type_counts[e['type']] = type_counts.get(e['type'], 0) + 1
    total_encounters = sum(e['encounter_count'] for e in ENTITIES)

    return html.Div([
        page_header('ENTITY BRAIN', f'{len(ENTITIES)} entities known // accumulated understanding over {total_encounters} encounters'),

        html.Div([
            html.Div([
                html.P(str(type_counts.get(t, 0)), style={
                    'fontSize': '22px', 'fontWeight': '700', 'color': col,
                    'margin': '0 0 2px 0', 'textAlign': 'center',
                }),
                html.P(t, style={'fontSize': '9px', 'color': S[500], 'textAlign': 'center'}),
            ], className='card-border', style={
                'borderRadius': '8px', 'padding': '12px',
                'border': f'1px solid {col}33',
                'background': f'linear-gradient(135deg, {V[700]} 0%, {V[800]} 100%)',
            })
            for t, col in TYPE_COLORS.items()
        ], style={'display': 'grid', 'gridTemplateColumns': 'repeat(5, 1fr)', 'gap': '8px', 'marginBottom': '20px'}),

        dcc.Store(id='entities-filter-state', data='ALL'),
        dcc.Store(id='entities-sort-state', data={'by': 'encounter_count', 'desc': True}),

        html.Div([
            html.Div(id='entities-type-buttons', children=_render_entity_type_buttons('ALL')),
            html.Div([
                html.Span('sort:', style={'fontSize': '10px', 'color': S[500]}),
                html.Div(id='entities-sort-buttons', children=_render_entity_sort_buttons('encounter_count', True)),
            ], style={'display': 'flex', 'alignItems': 'center', 'gap': '8px', 'marginLeft': 'auto'}),
            html.Div([
                html.Div(icon_search(S[500]), style={
                    'position': 'absolute', 'left': '10px', 'top': '50%',
                    'transform': 'translateY(-50%)',
                }),
                dcc.Input(id='entities-search', type='text', placeholder='search entities...',
                          debounce=True, style={'width': '176px', 'padding': '4px 10px 4px 30px'}),
            ], style={'position': 'relative'}),
        ], style={'display': 'flex', 'alignItems': 'center', 'gap': '8px',
                  'flexWrap': 'wrap', 'marginBottom': '16px'}),

        html.Div(id='entities-list', children=_render_entities('ALL', 'encounter_count', True, '')),
    ])

def _render_entity_type_buttons(active):
    types = [('ALL', None)] + list(TYPE_COLORS.items())
    btns = []
    for t, col in types:
        is_active = t == active
        c = col or C['cyan']
        btns.append(html.Button(t, id={'type': 'entity-type-btn', 'index': t}, n_clicks=0, style={
            'fontFamily': FONT, 'fontSize': '10px', 'padding': '4px 10px',
            'borderRadius': '4px', 'cursor': 'pointer', 'transition': 'all 150ms',
            'border': f'1px solid {c + "4d" if is_active else BORDER}',
            'backgroundColor': c + '1a' if is_active else 'transparent',
            'color': c if is_active else S[400],
        }))
    return html.Div(btns, style={'display': 'flex', 'gap': '4px', 'flexWrap': 'wrap'})

def _render_entity_sort_buttons(sort_by, sort_desc):
    opts = [('encounter_count', 'encounter count'), ('name', 'name'), ('last_updated', 'last updated')]
    btns = []
    for s, label in opts:
        is_active = s == sort_by
        arrow = icon_chevron_down(C['cyan']) if (is_active and sort_desc) else (icon_chevron_up(C['cyan']) if is_active else None)
        btns.append(html.Button(
            [label] + ([html.Span(style={'marginLeft': '4px', 'display': 'inline-flex'}), arrow] if arrow else []),
            id={'type': 'entity-sort-btn', 'index': s}, n_clicks=0,
            style={
                'fontFamily': FONT, 'fontSize': '10px', 'padding': '4px 8px',
                'borderRadius': '4px', 'cursor': 'pointer', 'display': 'inline-flex',
                'alignItems': 'center', 'gap': '4px', 'transition': 'all 150ms',
                'border': f'1px solid {C["cyan"] + "4d" if is_active else BORDER}',
                'backgroundColor': C['cyan'] + '1a' if is_active else 'transparent',
                'color': C['cyan'] if is_active else S[400],
            }
        ))
    return html.Div(btns, style={'display': 'flex', 'gap': '4px'})

def _render_entities(filter_type, sort_by, sort_desc, search):
    filtered = [
        e for e in ENTITIES
        if (filter_type == 'ALL' or e['type'] == filter_type)
        and (not search or search.lower() in e['name'].lower()
             or search.lower() in e['unit7_understanding'].lower())
    ]
    if sort_by == 'name':
        filtered.sort(key=lambda e: e['name'], reverse=sort_desc)
    elif sort_by == 'last_updated':
        filtered.sort(key=lambda e: e['last_updated'], reverse=sort_desc)
    else:
        filtered.sort(key=lambda e: e['encounter_count'], reverse=sort_desc)

    max_count = max(e['encounter_count'] for e in ENTITIES)
    items = []
    for e in filtered:
        col = TYPE_COLORS.get(e['type'], C['cyan'])
        pct = (e['encounter_count'] / max_count) * 100
        items.append(html.Div([
            html.Div([
                html.Div([
                    html.Div([
                        html.Span(e['name'], style={'fontSize': '14px', 'fontWeight': '600',
                                                     'color': S['white'], 'marginRight': '8px'}),
                        html.Span(e['type'], style={
                            'fontSize': '8px', 'padding': '2px 6px', 'borderRadius': '3px',
                            'color': col, 'backgroundColor': col + '1a', 'border': f'1px solid {col}33',
                        }),
                        html.Span('seeded', style={
                            'fontSize': '8px', 'padding': '2px 6px', 'borderRadius': '3px',
                            'color': S[600], 'backgroundColor': BORDER + '80',
                            'border': f'1px solid {BORDER}', 'marginLeft': '6px',
                        }) if e['first_seen_post_id'] == 'seed' else html.Span(),
                    ], style={'display': 'flex', 'alignItems': 'center', 'marginBottom': '6px'}),
                    # Encounter bar
                    html.Div([
                        html.Div([
                            html.Div(style={
                                'height': '100%', 'width': f'{pct}%',
                                'backgroundColor': col, 'borderRadius': '2px',
                                'transition': 'width 500ms',
                            })
                        ], style={'flex': '1', 'height': '4px', 'backgroundColor': V[900],
                                  'borderRadius': '2px', 'overflow': 'hidden'}),
                        html.Span(f'×{e["encounter_count"]}', style={
                            'fontSize': '12px', 'fontWeight': '700', 'color': col, 'marginLeft': '8px',
                        }),
                    ], style={'display': 'flex', 'alignItems': 'center'}),
                ], style={'flex': '1'}),
                html.Div([
                    html.P('last seen', style={'fontSize': '9px', 'color': S[700], 'margin': '0'}),
                    html.P(fmt_date(e['last_updated'], '%d %b'),
                           style={'fontSize': '10px', 'color': S[400], 'margin': '0'}),
                ], style={'textAlign': 'right', 'flexShrink': '0'}),
            ], style={'display': 'flex', 'gap': '16px', 'alignItems': 'flex-start'}),

            html.Div([
                html.P('UNIT-7 UNDERSTANDING:', style={
                    'fontSize': '9px', 'color': S[500], 'margin': '0 0 4px 0', 'letterSpacing': '0.05em',
                }),
                html.P(f'"{e["unit7_understanding"]}"', style={
                    'fontSize': '12px', 'color': S[300], 'lineHeight': '1.6',
                    'fontStyle': 'italic', 'margin': '0',
                }),
            ], style={'marginTop': '12px', 'paddingTop': '12px', 'borderTop': f'1px solid {BORDER}'}),

        ], className='card-border', style={
            'borderRadius': '8px', 'padding': '16px', 'marginBottom': '8px',
            'border': f'1px solid {col}33',
            'background': f'linear-gradient(135deg, {V[700]} 0%, {V[800]} 100%)',
        }))
    return html.Div(items)


# ─── PAGE: PERSONALITY ────────────────────────────────────────────────────────
def page_personality():
    current = PERSONALITY[-1]
    previous = list(reversed(PERSONALITY[:-1]))

    return html.Div([
        page_header('PERSONALITY ENGINE', f'evolves every 14 posts // current version: v{current["version"]}'),

        # Active card
        html.Div([
            html.Div(className='scanline', style={
                'position': 'absolute', 'inset': '0', 'pointerEvents': 'none', 'borderRadius': '8px',
            }),
            html.Div([
                html.Div([
                    html.Div([
                        html.Div(icon_cpu(C['cyan'], 15), className='glow-cyan', style={
                            'width': '32px', 'height': '32px', 'borderRadius': '6px',
                            'backgroundColor': C['cyan'] + '26', 'border': f'1px solid {C["cyan"]}4d',
                            'display': 'flex', 'alignItems': 'center', 'justifyContent': 'center',
                        }),
                        html.Div([
                            html.P('ACTIVE PERSONALITY STATE', style={
                                'fontSize': '12px', 'fontWeight': '600', 'color': C['cyan'],
                                'letterSpacing': '0.05em', 'margin': '0',
                            }),
                            html.P(f'version {current["version"]} // {current["post_count"]} posts at evolution time',
                                   style={'fontSize': '10px', 'color': S[500]}),
                        ]),
                    ], style={'display': 'flex', 'gap': '12px', 'alignItems': 'flex-start'}),

                    html.Div([
                        html.Span([
                            html.Span(className='pulse-slow', style={
                                'display': 'inline-block', 'width': '6px', 'height': '6px',
                                'borderRadius': '50%', 'backgroundColor': C['green'],
                                'marginRight': '6px',
                            }),
                            'ACTIVE',
                        ], style={
                            'display': 'inline-flex', 'alignItems': 'center',
                            'fontSize': '10px', 'color': C['green'],
                            'backgroundColor': C['green'] + '1a', 'border': f'1px solid {C["green"]}40',
                            'padding': '4px 10px', 'borderRadius': '4px',
                        }),
                        html.P(fmt_date(current['updated_at']),
                               style={'fontSize': '9px', 'color': S[700], 'marginTop': '4px', 'textAlign': 'right'}),
                    ], style={'textAlign': 'right'}),
                ], style={'display': 'flex', 'justifyContent': 'space-between',
                          'alignItems': 'flex-start', 'marginBottom': '16px'}),

                html.Div([
                    html.P('// personality.text', style={'fontSize': '10px', 'color': S[500], 'marginBottom': '8px'}),
                    html.P(current['text'], style={
                        'fontSize': '14px', 'color': S[200], 'lineHeight': '1.7', 'margin': '0',
                    }),
                ], style={
                    'backgroundColor': V[900] + 'cc', 'border': f'1px solid {BORDER}',
                    'borderRadius': '6px', 'padding': '16px', 'marginBottom': '16px',
                }),

                html.Div([
                    html.Div([
                        html.P(f'v{current["version"]}', style={
                            'fontSize': '20px', 'fontWeight': '700', 'color': C['cyan'],
                            'textAlign': 'center', 'margin': '0',
                        }),
                        html.P('version', style={'fontSize': '9px', 'color': S[500], 'textAlign': 'center'}),
                    ], style={'backgroundColor': V[900] + 'cc', 'border': f'1px solid {BORDER}',
                              'borderRadius': '6px', 'padding': '12px'}),
                    html.Div([
                        html.P(str(current['post_count']), style={
                            'fontSize': '20px', 'fontWeight': '700', 'color': C['green'],
                            'textAlign': 'center', 'margin': '0',
                        }),
                        html.P('posts at evolution', style={'fontSize': '9px', 'color': S[500], 'textAlign': 'center'}),
                    ], style={'backgroundColor': V[900] + 'cc', 'border': f'1px solid {BORDER}',
                              'borderRadius': '6px', 'padding': '12px'}),
                    html.Div([
                        html.P('14', style={
                            'fontSize': '20px', 'fontWeight': '700', 'color': C['purple'],
                            'textAlign': 'center', 'margin': '0',
                        }),
                        html.P('posts per cycle', style={'fontSize': '9px', 'color': S[500], 'textAlign': 'center'}),
                    ], style={'backgroundColor': V[900] + 'cc', 'border': f'1px solid {BORDER}',
                              'borderRadius': '6px', 'padding': '12px'}),
                ], style={'display': 'grid', 'gridTemplateColumns': 'repeat(3, 1fr)', 'gap': '12px'}),
            ]),
        ], className='card-border glow-cyan', style={
            'borderRadius': '8px', 'padding': '24px', 'marginBottom': '16px',
            'border': f'1px solid {C["cyan"]}4d', 'position': 'relative', 'overflow': 'hidden',
            'background': f'linear-gradient(135deg, {V[700]} 0%, {V[800]} 100%)',
        }),

        # Next evolution
        html.Div([
            html.Div([
                html.Div([
                    icon_trending(C['purple'], 14),
                    html.Div([
                        html.P('next evolution', style={'fontSize': '12px', 'color': S[300], 'margin': '0'}),
                        html.P('triggers at 56 posts // 14 remaining',
                               style={'fontSize': '10px', 'color': S[500]}),
                    ], style={'marginLeft': '12px'}),
                ], style={'display': 'flex', 'alignItems': 'center'}),
                html.Div([
                    html.Div([
                        html.Div(style={
                            'height': '100%', 'width': '75%',
                            'background': f'linear-gradient(to right, {C["purple"]}, {C["cyan"]})',
                            'borderRadius': '3px',
                        }),
                    ], style={'width': '160px', 'height': '6px', 'backgroundColor': V[900],
                              'borderRadius': '3px', 'overflow': 'hidden', 'marginBottom': '4px'}),
                    html.P('42 / 56 posts', style={'fontSize': '9px', 'color': S[700], 'textAlign': 'right'}),
                ]),
            ], style={'display': 'flex', 'justifyContent': 'space-between', 'alignItems': 'center'}),
        ], className='card-border', style={
            'borderRadius': '8px', 'padding': '16px', 'marginBottom': '24px',
            'background': f'linear-gradient(135deg, {V[700]} 0%, {V[800]} 100%)',
        }),

        html.P('EVOLUTION HISTORY', style={'fontSize': '12px', 'color': S['white'],
               'letterSpacing': '0.05em', 'marginBottom': '16px'}),

        html.Div([
            html.Div(style={
                'position': 'absolute', 'left': '7px', 'top': '0', 'bottom': '0', 'width': '1px',
                'background': f'linear-gradient(to bottom, {C["purple"]}66, {BORDER}, transparent)',
            }),
            html.Div([
                html.Div([
                    html.Div(style={
                        'position': 'absolute', 'left': '-29px', 'top': '6px',
                        'width': '14px', 'height': '14px', 'borderRadius': '50%',
                        'border': f'2px solid {C["purple"]}66', 'backgroundColor': C['purple'] + '1a',
                    }),
                    html.Div([
                        html.Div([
                            html.Span(f'v{p["version"]}', style={
                                'fontSize': '10px', 'fontWeight': '700', 'color': C['purple'],
                                'backgroundColor': C['purple'] + '1a', 'border': f'1px solid {C["purple"]}33',
                                'padding': '2px 8px', 'borderRadius': '3px',
                            }),
                            html.Span(f'{p["post_count"]} posts', style={
                                'fontSize': '10px', 'color': S[500], 'marginLeft': '8px',
                            }),
                        ], style={'display': 'flex', 'alignItems': 'center'}),
                        html.Span(fmt_date(p['updated_at']), style={'fontSize': '10px', 'color': S[700]}),
                    ], style={'display': 'flex', 'justifyContent': 'space-between',
                              'alignItems': 'center', 'marginBottom': '8px'}),
                    html.P(p['text'], style={
                        'fontSize': '12px', 'color': S[400], 'lineHeight': '1.6', 'margin': '0',
                    }),
                ], className='card-border', style={
                    'position': 'relative', 'borderRadius': '8px', 'padding': '16px', 'marginBottom': '12px',
                    'background': f'linear-gradient(135deg, {V[700]} 0%, {V[800]} 100%)',
                })
                for p in previous
            ], style={'paddingLeft': '32px'}),
        ], style={'position': 'relative'}),
    ])


# ─── PAGE: USER PROFILES ──────────────────────────────────────────────────────
def page_user_profiles():
    return html.Div([
        html.Div([
            html.Div([
                html.H1('USER PROFILES', style={'fontSize': '18px', 'fontWeight': '700',
                         'color': S['white'], 'letterSpacing': '0.05em', 'margin': '0'}),
                html.P(f'{len(USER_PROFILES)} tracked commenters // {len(REPLIED_COMMENTS)} total replies sent',
                       style={'fontSize': '12px', 'color': S[500], 'marginTop': '4px'}),
            ]),
            html.Div([
                html.Div(icon_search(S[500]), style={
                    'position': 'absolute', 'left': '10px', 'top': '50%',
                    'transform': 'translateY(-50%)',
                }),
                dcc.Input(id='profiles-search', type='text', placeholder='search users...',
                          debounce=True, style={'width': '176px', 'padding': '6px 10px 6px 30px'}),
            ], style={'position': 'relative'}),
        ], style={'display': 'flex', 'justifyContent': 'space-between',
                  'alignItems': 'flex-start', 'marginBottom': '24px'}),

        dcc.Store(id='selected-profile', data=None),

        html.Div([
            html.Div(id='profile-list', style={'gridColumn': 'span 2'}),
            html.Div(id='profile-detail', style={'gridColumn': 'span 3'}),
        ], style={'display': 'grid', 'gridTemplateColumns': 'repeat(5, 1fr)', 'gap': '16px'}),
    ])

def _interaction_badge(count):
    if count >= 10:
        return html.Span('power user', style={
            'fontSize': '8px', 'padding': '2px 6px', 'borderRadius': '3px',
            'color': C['green'], 'backgroundColor': C['green'] + '1a', 'border': f'1px solid {C["green"]}40',
        })
    elif count >= 5:
        return html.Span('regular', style={
            'fontSize': '8px', 'padding': '2px 6px', 'borderRadius': '3px',
            'color': C['cyan'], 'backgroundColor': C['cyan'] + '1a', 'border': f'1px solid {C["cyan"]}4d',
        })
    return html.Span('occasional', style={
        'fontSize': '8px', 'padding': '2px 6px', 'borderRadius': '3px',
        'color': S[600], 'backgroundColor': BORDER + '80', 'border': f'1px solid {BORDER}',
    })

def _render_profile_list(search, selected):
    filtered = [u for u in USER_PROFILES
                if not search or search.lower() in u['username'].lower()
                or search.lower() in u['notes'].lower()]
    items = []
    for u in filtered:
        is_sel = u['username'] == selected
        items.append(html.Div([
            html.Div([
                html.Div(u['username'][0].upper(), style={
                    'width': '36px', 'height': '36px', 'borderRadius': '50%',
                    'border': f'2px solid {C["cyan"] + "66" if is_sel else BORDER}',
                    'backgroundColor': C['cyan'] + '1a' if is_sel else V[700],
                    'color': C['cyan'] if is_sel else S[500],
                    'fontSize': '14px', 'fontWeight': '700',
                    'display': 'flex', 'alignItems': 'center', 'justifyContent': 'center',
                    'flexShrink': '0',
                }),
                html.Div([
                    html.Div([
                        html.Span(f'@{u["username"]}', style={
                            'fontSize': '12px', 'fontWeight': '600',
                            'color': C['cyan'] if is_sel else S[200],
                        }),
                        _interaction_badge(u['interaction_count']),
                    ], style={'display': 'flex', 'justifyContent': 'space-between',
                              'alignItems': 'center', 'marginBottom': '4px'}),
                    html.P(u['notes'], style={
                        'fontSize': '10px', 'color': S[500], 'lineHeight': '1.5', 'margin': '0 0 8px 0',
                        'display': '-webkit-box', 'WebkitLineClamp': '2',
                        'WebkitBoxOrient': 'vertical', 'overflow': 'hidden',
                    }),
                    html.Div([
                        html.Span(f'{u["interaction_count"]} replies',
                                  style={'fontSize': '9px', 'color': S[700]}),
                        html.Span(fmt_date(u['last_reply'], '%d %b'),
                                  style={'fontSize': '9px', 'color': S[700]}),
                    ], style={'display': 'flex', 'gap': '12px'}),
                ], style={'flex': '1', 'minWidth': '0'}),
            ], style={'display': 'flex', 'gap': '12px'}),
        ], id={'type': 'profile-card', 'index': u['username']}, n_clicks=0,
           className='card-border', style={
            'borderRadius': '8px', 'padding': '16px', 'marginBottom': '8px', 'cursor': 'pointer',
            'border': f'1px solid {C["cyan"] + "4d" if is_sel else BORDER}',
            'backgroundColor': C['cyan'] + '08' if is_sel else 'transparent',
            'background': f'linear-gradient(135deg, {V[700]} 0%, {V[800]} 100%)',
        }))
    return html.Div(items)

def _render_profile_detail(selected):
    if not selected:
        return html.Div([
            html.Div([
                icon_user(S[700], 24),
                html.P('select a profile to view details',
                       style={'fontSize': '12px', 'color': S[600], 'marginTop': '8px'}),
            ], style={'textAlign': 'center'}),
        ], className='card-border', style={
            'borderRadius': '8px', 'height': '192px',
            'display': 'flex', 'alignItems': 'center', 'justifyContent': 'center',
            'background': f'linear-gradient(135deg, {V[700]} 0%, {V[800]} 100%)',
        })

    u = next((x for x in USER_PROFILES if x['username'] == selected), None)
    if not u:
        return html.Span()
    user_comments = [c for c in REPLIED_COMMENTS if c['username'] == selected]

    return html.Div([
        html.Div([
            html.Div(u['username'][0].upper(), style={
                'width': '56px', 'height': '56px', 'borderRadius': '50%',
                'border': f'2px solid {C["cyan"]}66', 'backgroundColor': C['cyan'] + '1a',
                'color': C['cyan'], 'fontSize': '22px', 'fontWeight': '700',
                'display': 'flex', 'alignItems': 'center', 'justifyContent': 'center', 'flexShrink': '0',
            }),
            html.Div([
                html.P(f'@{u["username"]}', style={
                    'fontSize': '14px', 'fontWeight': '600', 'color': S['white'], 'margin': '0 0 4px 0',
                }),
                _interaction_badge(u['interaction_count']),
                html.Div([
                    html.Span(f'{u["interaction_count"]} interactions',
                              style={'fontSize': '10px', 'color': S[500]}),
                    html.Span(f'last: {fmt_date(u["last_reply"])}',
                              style={'fontSize': '10px', 'color': S[500]}),
                ], style={'display': 'flex', 'gap': '16px', 'marginTop': '8px'}),
            ]),
        ], style={'display': 'flex', 'gap': '16px', 'marginBottom': '16px'}),

        html.Div([
            html.P('// unit7_assessment', style={'fontSize': '9px', 'color': S[700], 'marginBottom': '6px'}),
            html.P(f'"{u["notes"]}"', style={
                'fontSize': '12px', 'color': S[300], 'lineHeight': '1.6', 'fontStyle': 'italic', 'margin': '0',
            }),
        ], style={'backgroundColor': V[900] + 'cc', 'border': f'1px solid {BORDER}',
                  'borderRadius': '6px', 'padding': '12px', 'marginBottom': '16px'}),

        html.Div([
            html.P('INTERACTION HISTORY', style={
                'fontSize': '10px', 'color': S[500], 'letterSpacing': '0.05em', 'marginBottom': '12px',
            }),
            html.Div([
                html.Div([
                    html.Div([
                        html.Span('USER', style={'fontSize': '9px', 'color': S[600],
                                  'flexShrink': '0', 'marginTop': '8px', 'width': '32px'}),
                        html.Div(f'"{c["comment_text"]}"', style={
                            'fontSize': '11px', 'color': S[400], 'flex': '1',
                            'backgroundColor': V[700], 'border': f'1px solid {BORDER}',
                            'borderRadius': '4px', 'padding': '8px 12px',
                        }),
                    ], style={'display': 'flex', 'gap': '8px', 'alignItems': 'flex-start', 'marginBottom': '6px'}),
                    html.Div([
                        html.Span('U-7', style={'fontSize': '9px', 'color': C['cyan'],
                                  'flexShrink': '0', 'marginTop': '8px', 'width': '32px'}),
                        html.Div(f'"{c["reply_text"]}"', style={
                            'fontSize': '11px', 'color': S[200], 'fontStyle': 'italic', 'flex': '1',
                            'backgroundColor': C['cyan'] + '0d', 'border': f'1px solid {C["cyan"]}33',
                            'borderRadius': '4px', 'padding': '8px 12px',
                        }),
                    ], style={'display': 'flex', 'gap': '8px', 'alignItems': 'flex-start', 'marginBottom': '4px'}),
                    html.P(fmt_dt(c['timestamp']), style={
                        'fontSize': '9px', 'color': S[700], 'textAlign': 'right', 'margin': '0 0 12px 0',
                    }),
                ]) for c in user_comments
            ]) if user_comments else html.P('no replies in log', style={'fontSize': '11px', 'color': S[600]}),
        ]) if user_comments else html.Span(),

    ], className='card-border', style={
        'borderRadius': '8px', 'padding': '20px',
        'border': f'1px solid {C["cyan"]}40',
        'background': f'linear-gradient(135deg, {V[700]} 0%, {V[800]} 100%)',
        'position': 'sticky', 'top': '0',
    })


# ─── PAGE: REPLY LOG ──────────────────────────────────────────────────────────
def page_comments():
    return html.Div([
        html.Div([
            html.Div([
                html.H1('REPLY LOG', style={'fontSize': '18px', 'fontWeight': '700',
                         'color': S['white'], 'letterSpacing': '0.05em', 'margin': '0'}),
                html.P(f'{len(REPLIED_COMMENTS)} replied comments // {len(USER_PROFILES)} unique users',
                       style={'fontSize': '12px', 'color': S[500], 'marginTop': '4px'}),
            ]),
            html.Div([
                html.Div(icon_search(S[500]), style={
                    'position': 'absolute', 'left': '10px', 'top': '50%',
                    'transform': 'translateY(-50%)',
                }),
                dcc.Input(id='comments-search', type='text', placeholder='search comments...',
                          debounce=True, style={'width': '200px', 'padding': '6px 10px 6px 30px'}),
            ], style={'position': 'relative'}),
        ], style={'display': 'flex', 'justifyContent': 'space-between',
                  'alignItems': 'flex-start', 'marginBottom': '24px'}),

        html.Div([
            html.Div([
                html.P(str(len(REPLIED_COMMENTS)), style={
                    'fontSize': '22px', 'fontWeight': '700', 'color': C['cyan'],
                    'textAlign': 'center', 'margin': '0',
                }),
                html.P('total replies', style={'fontSize': '9px', 'color': S[500], 'textAlign': 'center'}),
            ], className='card-border', style={'borderRadius': '8px', 'padding': '12px',
               'background': f'linear-gradient(135deg, {V[700]} 0%, {V[800]} 100%)'}),
            html.Div([
                html.P(str(len(USER_PROFILES)), style={
                    'fontSize': '22px', 'fontWeight': '700', 'color': C['green'],
                    'textAlign': 'center', 'margin': '0',
                }),
                html.P('unique users', style={'fontSize': '9px', 'color': S[500], 'textAlign': 'center'}),
            ], className='card-border', style={'borderRadius': '8px', 'padding': '12px',
               'background': f'linear-gradient(135deg, {V[700]} 0%, {V[800]} 100%)'}),
            html.Div([
                html.P(f'{len(REPLIED_COMMENTS)/len(USER_PROFILES):.1f}', style={
                    'fontSize': '22px', 'fontWeight': '700', 'color': C['purple'],
                    'textAlign': 'center', 'margin': '0',
                }),
                html.P('avg per user', style={'fontSize': '9px', 'color': S[500], 'textAlign': 'center'}),
            ], className='card-border', style={'borderRadius': '8px', 'padding': '12px',
               'background': f'linear-gradient(135deg, {V[700]} 0%, {V[800]} 100%)'}),
            html.Div([
                html.P('100%', style={
                    'fontSize': '22px', 'fontWeight': '700', 'color': C['orange'],
                    'textAlign': 'center', 'margin': '0',
                }),
                html.P('deduplication', style={'fontSize': '9px', 'color': S[500], 'textAlign': 'center'}),
            ], className='card-border', style={'borderRadius': '8px', 'padding': '12px',
               'background': f'linear-gradient(135deg, {V[700]} 0%, {V[800]} 100%)'}),
        ], style={'display': 'grid', 'gridTemplateColumns': 'repeat(4, 1fr)',
                  'gap': '12px', 'marginBottom': '24px'}),

        html.Div(id='comments-list', children=_render_comments('')),
    ])

def _render_comments(search):
    filtered = [
        c for c in REPLIED_COMMENTS
        if not search or search.lower() in c['username'].lower()
        or search.lower() in c['comment_text'].lower()
        or search.lower() in c['reply_text'].lower()
    ]
    if not filtered:
        return html.Div([
            html.Div(icon_message(S[700], 24), style={'display': 'flex', 'justifyContent': 'center', 'marginBottom': '12px'}),
            html.P('no comments match your search', style={'fontSize': '14px', 'color': S[500]}),
            html.P('unit-7 awaits engagement.', style={'fontSize': '12px', 'color': S[700], 'marginTop': '4px'}),
        ], style={'textAlign': 'center', 'padding': '64px 0'})

    items = []
    for c in filtered:
        profile = next((u for u in USER_PROFILES if u['username'] == c['username']), None)
        items.append(html.Div([
            html.Div([
                html.Div([
                    html.Div(c['username'][0].upper(), style={
                        'width': '28px', 'height': '28px', 'borderRadius': '50%',
                        'border': f'1px solid {BORDER}', 'backgroundColor': V[700],
                        'color': S[400], 'fontSize': '11px', 'fontWeight': '700',
                        'display': 'flex', 'alignItems': 'center', 'justifyContent': 'center',
                        'flexShrink': '0',
                    }),
                    html.Span(f'@{c["username"]}', style={'fontSize': '12px', 'fontWeight': '600', 'color': S[200]}),
                    html.Span(f'({profile["interaction_count"]} total interactions)',
                              style={'fontSize': '9px', 'color': S[700]}) if profile else html.Span(),
                ], style={'display': 'flex', 'alignItems': 'center', 'gap': '8px'}),
                html.Div([
                    html.Span(f'post/{c["post_id"][-6:]}', style={'fontSize': '9px', 'color': S[700]}),
                    html.Span(fmt_dt(c['timestamp']), style={'fontSize': '9px', 'color': S[700]}),
                ], style={'display': 'flex', 'gap': '12px'}),
            ], style={'display': 'flex', 'justifyContent': 'space-between',
                      'alignItems': 'center', 'marginBottom': '12px'}),

            # Thread
            html.Div([
                html.Div([
                    html.Div([
                        html.Div(icon_message(S[500], 10), style={'display': 'flex'}),
                        html.Span('USER', style={'fontSize': '9px', 'color': S[500], 'width': '40px'}),
                    ], style={'display': 'flex', 'alignItems': 'center', 'gap': '6px', 'flexShrink': '0', 'paddingTop': '8px'}),
                    html.Div(f'"{c["comment_text"]}"', style={
                        'fontSize': '12px', 'color': S[300], 'flex': '1',
                        'backgroundColor': V[700], 'border': f'1px solid {BORDER}',
                        'borderRadius': '4px', 'padding': '8px 12px',
                    }),
                ], style={'display': 'flex', 'gap': '12px', 'marginBottom': '6px'}),

                html.Div(style={
                    'width': '1px', 'height': '12px', 'backgroundColor': C['cyan'] + '33',
                    'marginLeft': '52px', 'marginBottom': '6px',
                }),

                html.Div([
                    html.Div([
                        html.Div(style={
                            'width': '10px', 'height': '10px', 'borderRadius': '50%',
                            'border': f'1px solid {C["cyan"]}99', 'backgroundColor': C['cyan'] + '33',
                        }),
                        html.Span('U-7', style={'fontSize': '9px', 'color': C['cyan'], 'width': '32px'}),
                    ], style={'display': 'flex', 'alignItems': 'center', 'gap': '6px',
                              'flexShrink': '0', 'paddingTop': '8px'}),
                    html.Div(f'"{c["reply_text"]}"', style={
                        'fontSize': '12px', 'color': S[200], 'fontStyle': 'italic', 'flex': '1',
                        'backgroundColor': C['cyan'] + '0d', 'border': f'1px solid {C["cyan"]}33',
                        'borderRadius': '4px', 'padding': '8px 12px',
                    }),
                ], style={'display': 'flex', 'gap': '12px'}),
            ]),

            html.Div([
                html.Span(f'comment_id: {c["comment_id"]}', style={'fontSize': '9px', 'color': S[700]}),
                html.Span('deduplication: ✓ logged', style={'fontSize': '9px', 'color': S[700]}),
            ], style={
                'display': 'flex', 'justifyContent': 'space-between',
                'marginTop': '12px', 'paddingTop': '8px', 'borderTop': f'1px solid {BORDER}',
            }),
        ], className='card-border', style={
            'borderRadius': '8px', 'padding': '16px', 'marginBottom': '12px',
            'background': f'linear-gradient(135deg, {V[700]} 0%, {V[800]} 100%)',
            'transition': 'border-color 150ms',
        }))
    return html.Div(items)


# ─── APP ──────────────────────────────────────────────────────────────────────
app = dash.Dash(__name__, suppress_callback_exceptions=True)
app.title = 'UNIT-7 // CONTROL PANEL'

app.layout = html.Div([
    dcc.Store(id='current-page', data='overview'),

    html.Div([
        # Sidebar (replaced by callback)
        html.Div(id='sidebar-container'),

        # Right side: topbar + content
        html.Div([
            build_topbar(),
            html.Div([
                html.Div(id='page-content', style={'maxWidth': '1280px', 'margin': '0 auto'}),
            ], style={'flex': '1', 'overflowY': 'auto', 'padding': '24px'}),
        ], style={'flex': '1', 'display': 'flex', 'flexDirection': 'column', 'overflow': 'hidden'}),
    ], style={
        'display': 'flex', 'height': '100vh', 'overflow': 'hidden',
        'backgroundColor': V[900],
    }),
], style={'backgroundColor': V[900]})


# ─── CALLBACKS ────────────────────────────────────────────────────────────────
@app.callback(
    Output('current-page', 'data'),
    [Input({'type': 'nav-btn', 'index': key}, 'n_clicks') for key, _, __ in NAV_ITEMS],
    prevent_initial_call=True,
)
def switch_page(*args):
    ctx = callback_context
    if not ctx.triggered:
        return 'overview'
    return ctx.triggered_id['index']


@app.callback(
    [Output('page-content', 'children'), Output('sidebar-container', 'children')],
    Input('current-page', 'data'),
)
def render_view(page):
    pages = {
        'overview':      page_overview,
        'posts':         page_posts,
        'observations':  page_observations,
        'entities':      page_entities,
        'personality':   page_personality,
        'user_profiles': page_user_profiles,
        'reply_log':     page_comments,
    }
    return pages.get(page, page_overview)(), build_sidebar(page)


# Posts callbacks
@app.callback(
    [Output('posts-buttons-row', 'children'), Output('posts-filter-state', 'data')],
    Input({'type': 'post-filter-btn', 'index': dash.ALL}, 'n_clicks'),
    State('posts-filter-state', 'data'),
    prevent_initial_call=True,
)
def update_post_filter(_, current):
    ctx = callback_context
    if not ctx.triggered:
        return _render_post_filter_buttons(current), current
    new_filter = ctx.triggered_id['index']
    return _render_post_filter_buttons(new_filter), new_filter

@app.callback(
    Output('posts-grid', 'children'),
    [Input('posts-filter-state', 'data'), Input('posts-search', 'value')],
)
def update_posts_grid(filter_type, search):
    return _render_posts_grid(filter_type or 'ALL', search or '')


# Entities callbacks
@app.callback(
    [Output('entities-type-buttons', 'children'), Output('entities-filter-state', 'data')],
    Input({'type': 'entity-type-btn', 'index': dash.ALL}, 'n_clicks'),
    State('entities-filter-state', 'data'),
    prevent_initial_call=True,
)
def update_entity_filter(_, current):
    ctx = callback_context
    if not ctx.triggered:
        return _render_entity_type_buttons(current), current
    new_filter = ctx.triggered_id['index']
    return _render_entity_type_buttons(new_filter), new_filter

@app.callback(
    [Output('entities-sort-buttons', 'children'), Output('entities-sort-state', 'data')],
    Input({'type': 'entity-sort-btn', 'index': dash.ALL}, 'n_clicks'),
    State('entities-sort-state', 'data'),
    prevent_initial_call=True,
)
def update_entity_sort(_, current):
    ctx = callback_context
    if not ctx.triggered:
        return _render_entity_sort_buttons(current['by'], current['desc']), current
    clicked = ctx.triggered_id['index']
    new_state = {'by': clicked, 'desc': not current['desc'] if clicked == current['by'] else True}
    return _render_entity_sort_buttons(new_state['by'], new_state['desc']), new_state

@app.callback(
    Output('entities-list', 'children'),
    [Input('entities-filter-state', 'data'), Input('entities-sort-state', 'data'),
     Input('entities-search', 'value')],
)
def update_entities(filter_type, sort_state, search):
    s = sort_state or {'by': 'encounter_count', 'desc': True}
    return _render_entities(filter_type or 'ALL', s['by'], s['desc'], search or '')


# User profiles callbacks
@app.callback(
    Output('selected-profile', 'data'),
    Input({'type': 'profile-card', 'index': dash.ALL}, 'n_clicks'),
    State('selected-profile', 'data'),
    prevent_initial_call=True,
)
def select_profile(_, current):
    ctx = callback_context
    if not ctx.triggered:
        return current
    clicked = ctx.triggered_id['index']
    return None if clicked == current else clicked

@app.callback(
    [Output('profile-list', 'children'), Output('profile-detail', 'children')],
    [Input('profiles-search', 'value'), Input('selected-profile', 'data')],
)
def update_profiles(search, selected):
    return _render_profile_list(search or '', selected), _render_profile_detail(selected)


# Comments callback
@app.callback(
    Output('comments-list', 'children'),
    Input('comments-search', 'value'),
)
def update_comments(search):
    return _render_comments(search or '')


if __name__ == '__main__':
    app.run(debug=True, port=8050)
