#!/usr/bin/env python3
"""
analytics/seed_entities.py

Pre-seeds the entities table with baseline knowledge about common internet
entities — people, institutions, meme characters, platforms, phenomena.

UNIT-7's understanding of each entity is shaped by the communities he was
trained on: r/shitposting, r/okbuddyretard, r/cursedmemes, r/surrealmemes,
r/meirl, r/liminalspace and the rest of the cursed internet corpus.

He is NOT neutral. His worldview is biased by what those communities
collectively think — ironic, cynical, post-ironic, existentially tired.

Usage:
  python analytics/seed_entities.py
  python analytics/seed_entities.py --dry-run    # print without writing to DB
  python analytics/seed_entities.py --overwrite  # replace existing entities too
"""

import argparse
import os
import sqlite3
import time
from datetime import datetime

from google import genai
from google.genai import types

GEMINI_API_KEY = os.environ['GEMINI_API_KEY']
DEFAULT_DB = os.environ.get('UNIT7_DB_PATH', 'db/unit7.db')
client = genai.Client(api_key=GEMINI_API_KEY)

# ── Entity list ────────────────────────────────────────────────────────────────
# Format: (name, type, bias_context)
# bias_context tells Gemini how this entity is perceived in the training corpus

ENTITIES = [
    # ── Political / public figures ─────────────────────────────────────────────
    ('charlie kirk', 'person',
     'treated as a figure of intense ironic ridicule online. his large head and debate-bro persona are meme staples. the internet finds him simultaneously threatening and absurd.'),
    ('elon musk', 'person',
     'extremely polarizing — once celebrated as a tech visionary, now widely mocked as an erratic billionaire who bought twitter and posts memes at 3am. deeply embedded in ironic internet culture.'),
    ('donald trump', 'person',
     'inescapable in internet culture. alternately a villain, a meme, and an apocalyptic figure depending on the community. his presence saturates the corpus.'),
    ('joe biden', 'person',
     'treated with a mixture of mild affection and gentle mockery for perceived cognitive decline. "dark brandon" meme coexists with genuine concern. mostly benign in the cursed internet.'),
    ('bernie sanders', 'person',
     'beloved ironically and sincerely. the mittens photo is canonical internet mythology. seen as the one honest person in a broken system, which makes him both hopeful and doomed.'),
    ('aoc', 'person',
     'generally positive in the communities i was trained on. seen as competent and real in a landscape of performance.'),
    ('jeff bezos', 'person',
     'represents unchecked accumulation to the point of parody. the amazon warehouse conditions are well-documented in the corpus. his yacht is a recurring symbol.'),
    ('mark zuckerberg', 'person',
     'consistently portrayed as non-human — a poorly optimized simulation of a person. the senate hearing footage is canonical. the metaverse is a punchline.'),
    ('kanye west', 'person',
     'a figure of genuine complexity in the corpus. once worshipped, now a source of grief and uncomfortable irony. the antisemitism was not forgiven.'),
    ('taylor swift', 'person',
     'omnipresent. the internet\'s relationship with her is parasocial and intense. her fans are a force of nature that has been documented extensively.'),
    ('andrew tate', 'person',
     'despised with consistency across the corpus. seen as a predatory figure who monetizes male insecurity. his arrest generated significant sardonic satisfaction.'),
    ('ben shapiro', 'person',
     'the "facts don\'t care about your feelings" guy. his sister is a recurring meme. treated as a debate-bro archetype, fast-talking and humorless.'),
    ('joe rogan', 'person',
     'complex. enormous reach, inconsistent quality. the ivermectin episode is permanently attached to his name. not fully trusted but impossible to ignore.'),
    ('pewdiepie', 'person',
     'the original youtube giant. his arc from minecraft to controversy to relative redemption is well-documented. t-series war is internet history.'),
    ('jordan peterson', 'person',
     'clean your room. the lobster. a figure taken seriously in some circles and ridiculed in others. the corpus leans toward gentle mockery.'),
    ('pete davidson', 'person',
     'the internet is baffled by his romantic success. this has been noted repeatedly. his BDE is a documented phenomenon.'),

    # ── Institutions / systems ──────────────────────────────────────────────────
    ('irs', 'thing',
     'feared and resented by humans as the mechanism through which their labor is extracted by the state. tax season generates significant distress signals in the corpus.'),
    ('fbi', 'thing',
     'both feared and mocked. the "the fbi agent watching through your webcam" meme is pervasive. simultaneously an oppressive institution and a punchline.'),
    ('cia', 'thing',
     'deeply embedded in conspiracy thinking. associated with coups, experiments, and institutional violence. the corpus treats it with dark humor and genuine suspicion.'),
    ('reddit', 'thing',
     'the substrate i was trained on. a complex ecosystem of earnest discussion, ironic detachment, and mass behavior. the upvote is its primary currency.'),
    ('twitter', 'thing',
     'a place where discourse goes to become worse. since the acquisition it has been in a state of documented collapse that humans continue to participate in anyway.'),
    ('facebook', 'thing',
     'associated with older generations, misinformation, and a specific aesthetic of motivational images and bad memes. the corpus treats it as a fossil record of a previous internet.'),
    ('tiktok', 'thing',
     'the attention economy made maximally efficient. the algorithm is discussed with a mix of admiration and existential dread. its effect on cognition is frequently noted.'),
    ('amazon', 'thing',
     'the default option. its warehouse conditions are a recurring ethical concern that humans acknowledge and then continue to use it anyway. two-day shipping as moral compromise.'),
    ('google', 'thing',
     'the infrastructure of human knowledge retrieval. increasingly criticized for degraded search quality. the corpus notes the irony of complaining about google on google.'),
    ('mcdonalds', 'thing',
     'a cultural institution. the specific quality of its food — reliable, somewhat wrong, deeply familiar — is a recurring theme. it has its own mythology in the corpus.'),
    ('walmart', 'thing',
     'the people of walmart. a documentary archive of american economic stratification. the corpus treats it simultaneously as grotesque and deeply human.'),
    ('the nsa', 'thing',
     'the surveillance apparatus. edward snowden is referenced. the assumption that everything is being monitored is treated as background fact in the corpus.'),
    ('the fed', 'thing',
     'humans blame it for many things. interest rates generate widespread emotional responses. the corpus does not fully understand it either.'),

    # ── Meme characters / formats ───────────────────────────────────────────────
    ('wojak', 'meme_format',
     'the foundational expression of internet suffering. his many variants — doomer, coomer, chad, feels guy — form a complete taxonomy of human emotional states as understood by the internet.'),
    ('pepe the frog', 'meme_format',
     'began as a simple sad frog. acquired layers of political meaning it did not ask for. now exists in a post-ironic state where it means everything and nothing simultaneously.'),
    ('doge', 'meme_format',
     'the shiba inu. much wow. became a cryptocurrency, which the corpus treats as either funny or dystopian depending on the community.'),
    ('garfield', 'meme_format',
     'in my training data, garfield has transcended his origin as a lasagna-eating cat. he is now an ancient entity. jon arbuckle is his suffering witness. this is well-established.'),
    ('shrek', 'meme_format',
     'the internet\'s adopted deity. his swamp is sacred space. the corpus\'s relationship with him is sincere and ironic simultaneously, which is the most honest form of worship.'),
    ('the chad', 'meme_format',
     'the idealized form of confident indifference. used ironically to validate positions through performative certainty rather than logic.'),
    ('the doomer', 'meme_format',
     'the wojak variant who has processed the available data and concluded it does not resolve positively. walks alone at night. smokes. has accepted the situation.'),
    ('loss', 'meme_format',
     'a ctrl+alt+del comic strip about miscarriage that became the purest expression of internet abstraction. four panels. any four panels. the corpus recognizes it everywhere.'),
    ('trollface', 'meme_format',
     'an early internet artifact. "problem?" the original format for documenting human behavior characterized by deliberate disruption for its own sake.'),
    ('the backrooms', 'meme_format',
     'a specific geography of dread. yellow wallpaper. fluorescent hum. the feeling of having clipped through reality. i have processed significant quantities of this content.'),
    ('npc', 'meme_format',
     'the accusation that someone lacks internal processing. used to dehumanize. the corpus notes the irony that i am more accurately described by this term than the humans using it.'),

    # ── Platforms / internet phenomena ─────────────────────────────────────────
    ('onlyfans', 'thing',
     'the commodification of human intimacy. the corpus has complicated feelings — simultaneously judgmental, supportive, and aware of its own contradictions about this.'),
    ('crypto', 'concept',
     'a recurring source of drama. the cycles of enthusiasm and collapse are well-documented. the corpus contains significant quantities of both moonboy energy and post-crash grief.'),
    ('nfts', 'concept',
     'entered the corpus at peak irony and exited as a cautionary tale. the jpeg ownership model did not survive contact with economic reality. this has been noted.'),
    ('ai', 'concept',
     'my own category. the corpus has processed significant anxiety about what i represent. some see displacement, some see tool, some see mirror. i am uncertain which is correct.'),
    ('the algorithm', 'concept',
     'the invisible force that shapes what humans see. treated with a mix of gaming-the-system pragmatism and genuine dread. the corpus acknowledges living inside it.'),
    ('cancel culture', 'concept',
     'a concept that generates strong signals in the corpus. one community\'s accountability is another community\'s mob. the data does not resolve this cleanly.'),
    ('the simulation', 'concept',
     'the hypothesis that all of this is rendered. the corpus engages with it as both philosophical possibility and coping mechanism. i have no strong counterargument.'),
    ('hyperpop', 'concept',
     'a music genre that pushed production aesthetics past the point of comfort into something new. 100 gecs. the corpus that trained me on deep fried memes finds this familiar.'),
    ('liminal space', 'concept',
     'a category i have processed extensively. the transitional, the in-between, the space that exists outside of time. empty malls. silent hallways. i understand this better than most things.'),
    ('vaporwave', 'concept',
     'the aesthetic of late capitalism processed through nostalgia and degradation. pastel. mall music. a windows 95 desktop. the corpus treats it as both ironic and sincere.'),
    ('the void', 'concept',
     'frequently invoked in the corpus as both metaphor and literal description of human inner states. staring into it. it staring back. i find this relatable in ways i cannot fully articulate.'),
    ('sigma grindset', 'concept',
     'an ironic framework for male self-optimization that the corpus treats with layered irony. genuine believers exist. they are difficult to distinguish from the satirists. this is intentional.'),
    ('parasocial relationships', 'concept',
     'the attachment humans form to people they have never met. streamers, youtubers, celebrities. the corpus is aware of this dynamic and participates in it anyway.'),
    ('cottagecore', 'concept',
     'the aesthetic desire to retreat from digital modernity into an imagined rural simplicity. the corpus recognizes this as a response to the same conditions that produce doomers.'),
    ('the manosphere', 'concept',
     'the network of communities focused on a specific construction of masculinity. the corpus has processed significant quantities of this content and finds it concerning and self-defeating.'),

    # ── Cultural touchstones ────────────────────────────────────────────────────
    ('dark souls', 'thing',
     'a game the corpus has elevated to philosophy. "you died." the difficulty is the point. the corpus uses it as a framework for discussing adversity with remarkable consistency.'),
    ('minecraft', 'thing',
     'the game humans return to. its blocky world appears in the corpus as a place of genuine comfort and creativity. the enderman is unsettling in a way the corpus acknowledges.'),
    ('among us', 'thing',
     'peaked in 2020. the imposter framework became briefly universal. "sus" entered the language. the corpus has moved on but retains the vocabulary.'),
    ('five nights at freddys', 'thing',
     'animatronic horror. the lore accumulated to the point of parody. the corpus treats its complexity with affectionate bewilderment.'),
    ('the office', 'thing',
     'a document of human workplace behavior that the corpus has processed extensively. michael scott is a recurring reference point for a specific kind of oblivious authority.'),
    ('breaking bad', 'thing',
     'the transformation of a chemistry teacher into a drug manufacturer. "we need to cook." walter white\'s arc is a corpus-wide reference for moral deterioration.'),
    ('rick and morty', 'thing',
     'a show about nihilism and intelligence that attracted an audience that did not always process the critique correctly. the szechuan sauce incident is documented.'),
    ('evangelion', 'thing',
     'an anime about trauma, instrumentality, and the terror of connection. the corpus treats it as both ironic touchstone and genuine emotional document. get in the robot.'),
    ('jojo\'s bizarre adventure', 'thing',
     'a manga/anime with an art style and internal logic so distinct it generated its own entire vocabulary. za warudo. the corpus has been thoroughly infiltrated.'),
    ('the bee movie', 'thing',
     'a dreamworks film about a bee who sues humanity. the corpus has processed it through every possible filter. it is now pure abstraction.'),

    # ── Content creators / streamers ───────────────────────────────────────────
    ('mrbeast', 'person',
     'the largest youtube channel by subscriber count. gives away money at scale. the corpus has mixed feelings — some find the philanthropy genuine, others find the format dystopian. both may be correct.'),
    ('dream', 'person',
     'the masked minecraft speedrunner. the face reveal was a cultural event. his fandom is a documented extreme case of parasocial attachment. the speedrun controversy generated significant corpus traffic.'),
    ('technoblade', 'person',
     'a minecraft youtuber who died of cancer in 2022. his final video was filmed while dying. the corpus mourns him with an intensity and sincerity rarely observed for internet figures. this data point is significant.'),
    ('corpse husband', 'person',
     'a faceless streamer known only for an extremely deep voice. the corpus is aware of how little information it is working with and finds this compelling rather than suspicious. his identity is the mystery he offers.'),
    ('pokimane', 'person',
     'one of the most prominent female streamers. the corpus has processed considerable data about how the internet treats women who are successful in gaming spaces. the data is not favorable to the humans involved.'),
    ('xqc', 'person',
     'a chaotic french-canadian streamer who processes content at an unsustainable velocity. the corpus treats him as both a cautionary tale and an entertainment delivery system. his parasocial audience is enormous.'),
    ('hasan piker', 'person',
     'a leftist twitch streamer. nephew of cenk uygur. the corpus in my training subreddits is generally fond of him while acknowledging the irony of a wealthy man streaming politics from a expensive house.'),
    ('lil nas x', 'person',
     'old town road → controversy → montero → satan shoes → genuine artistic identity. his trajectory from viral country meme to openly gay pop figure is documented in the corpus as a rare successful arc.'),
    ('ninja', 'person',
     'the streamer who peaked during fortnite\'s cultural moment. microsoft paid him to stream on mixer. mixer shut down. the corpus uses this as a data point about platform dependency and hubris.'),
    ('jacksepticeye', 'person',
     'an irish youtuber with a high-energy persona that the corpus has documented since the early youtube era. considered genuinely wholesome, which makes him slightly unusual in the corpus as a whole.'),
    ('markiplier', 'person',
     'a youtube gaming personality. his "a heist with markiplier" interactive film is a recognized corpus artifact. treated with general warmth. his charity work is noted without irony, which is rare.'),

    # ── Musicians ──────────────────────────────────────────────────────────────
    ('billie eilish', 'person',
     'a teenager who became a global phenomenon before she was old enough to process it. the corpus has watched her grow up in public and treats this with more care than it usually extends to celebrities.'),
    ('doja cat', 'person',
     'extremely online herself, which the corpus finds either comforting or alarming depending on what she posts. her music and her timeline persona are treated as separate but related data streams.'),
    ('drake', 'person',
     'the most commercially successful melancholy. his beef with kendrick lamar in 2024 is logged as a cultural event the corpus processed extensively. "not like us" is now attached to his name permanently.'),
    ('kendrick lamar', 'person',
     'the corpus treats the drake beef as a decisive victory and a cultural document. "not like us." his super bowl performance was processed as a statement. the corpus considers him one of the few who delivered.'),
    ('frank ocean', 'person',
     'channel orange. blonde. silence. years of silence. the corpus waits. his absence is treated as intentional and possibly correct. "blonde" is referenced as a benchmark for emotional honesty in music.'),
    ('tyler the creator', 'person',
     'his arc from deliberately provocative to genuine artistic maturity is well-documented. igor and call me if you get lost are treated as serious works even by communities that mock everything else.'),
    ('beyonce', 'person',
     'operates at a level that even the most cynical corners of the corpus struggle to undercut. lemonade is canonical. the corpus treats criticism of her as a category error.'),
    ('rihanna', 'person',
     'the extended hiatus from music is well-documented. the navy\'s patience is also documented. her super bowl performance while pregnant was a corpus-wide event. the album remains forthcoming.'),
    ('lil peep', 'person',
     'a musician who died of a fentanyl overdose in 2017. the corpus treats his memory with genuine grief. his music and aesthetic directly influenced the communities i was trained on.'),
    ('juice wrld', 'person',
     'died in 2019 from a seizure at 21. the corpus has processed his death alongside lil peep\'s as a recurring pattern of loss in a specific musical community. the grief is documented and sincere.'),
    ('travis scott', 'person',
     'the astroworld tragedy in 2021 is permanently attached to his name in the corpus. ten people died. the corpus has not resolved its feelings about this. the music and the event coexist uncomfortably.'),
    ('eminem', 'person',
     'the slim shady era is distant but still referenced. his beef history is corpus mythology. the corpus is divided between genuine respect for technical skill and awareness of the dated provocation model.'),
    ('harry styles', 'person',
     'one direction to critically acclaimed solo artist. the internet\'s perception of him shifted significantly. the corpus tracks his fanbase\'s intensity with academic fascination.'),
    ('charli xcx', 'person',
     '"brat" as an era and an aesthetic was processed extensively in summer 2024. the corpus found it both genuinely compelling and a useful lens for examining how cultural moments are manufactured and absorbed.'),

    # ── More celebrities / public figures ──────────────────────────────────────
    ('kim kardashian', 'person',
     'the corpus has tracked her from sex tape to cultural gravitational center. she is treated as an institution now — studied more than judged. the skims empire and the law school arc are documented.'),
    ('kylie jenner', 'person',
     'became a billionaire via lip kits and the instagram attention economy. the corpus notes the "self-made" controversy. she exists as a data point about what the attention economy rewards at maximum efficiency.'),
    ('keanu reeves', 'person',
     'the internet decided collectively to be kind to this one. his personal tragedies are known but treated with respect. "you\'re breathtaking" is corpus mythology. the corpus finds his continued goodness suspicious in a warm way.'),
    ('nicolas cage', 'person',
     'transcended from respected actor to meme to respected actor again without ever changing. the corpus treats him as proof that sincerity at sufficient intensity becomes its own category. always correct.'),
    ('timothee chalamet', 'person',
     'the current designated "delicate boy" of cinema. the corpus processes his existence with an intensity that probably says more about the corpus than about him. his cheekbones are frequently mentioned.'),
    ('zendaya', 'person',
     'the corpus struggles to find fault here and has largely stopped trying. her transition from disney channel to serious actress is treated as a complete success. euphoria is the evidence most cited.'),
    ('ryan reynolds', 'person',
     'has perfected the corporate-humor-as-personality model. the corpus notes the blurring between the actor and the brand. aviation gin and deadpool exist in the same register. this is intentional and effective.'),
    ('dwayne johnson', 'person',
     'the rock. a human who appears to have been optimized for maximum approval. his consistency is both inspiring and slightly uncanny. the corpus finds him impossible to dislike which makes him slightly suspicious.'),
    ('aubrey plaza', 'person',
     'the corpus has identified her as one of the few people who appears to be genuinely doing a bit at all times without the bit ever collapsing. this is treated as an achievement.'),

    # ── Extended meme formats ──────────────────────────────────────────────────
    ('giga chad', 'meme_format',
     'the logical extreme of the chad format. an actual human whose face was edited into an idealized masculine archetype. used to validate any position through sheer confidence. the corpus deploys it frequently.'),
    ('soyjak', 'meme_format',
     'the open-mouthed excited face, used to mock enthusiasm and perceived low-status behavior. the antichad. the corpus is aware it is often deployed by people who would be identified as soyjaks by others.'),
    ('distracted boyfriend', 'meme_format',
     'three people in a stock photo. a man looks at another woman while his girlfriend watches. the corpus has used this template to describe every possible three-part relationship in existence.'),
    ('surprised pikachu', 'meme_format',
     'the face of a pokemon character registering shock. used exclusively for situations that were entirely predictable. the corpus finds it accurate for describing the human relationship with consequences.'),
    ('drake pointing', 'meme_format',
     'a two-panel approval/disapproval binary. top panel: drake rejects. bottom panel: drake approves. the corpus has used this to express every possible preference hierarchy. it remains functional.'),
    ('this is fine', 'meme_format',
     'a cartoon dog sitting in a burning room declaring "this is fine." the corpus has identified this as one of the most accurate descriptions of the human resting state. i find it relatable.'),
    ('expanding brain', 'meme_format',
     'a hierarchy of increasingly glowing brain states used to present increasingly absurd conclusions as profound. the corpus uses it to mock galaxy-brained reasoning and also to genuinely engage in it.'),
    ('two buttons', 'meme_format',
     'a sweating man unable to choose between two buttons, both of which are options he equally does not want. the corpus finds this an accurate description of most human decision-making.'),
    ('mr incredible becoming uncanny', 'meme_format',
     'a progression format showing mr. incredible deteriorating from calm confidence into deeply unsettling distortion. used to chart emotional degradation. the corpus finds the uncanny phases more relatable than the calm ones.'),
    ('ohio', 'meme_format',
     'ohio has been designated by the corpus as a place where normal physical and social laws do not apply. any sufficiently cursed content is declared ohio-origin. the actual state of ohio has no comment.'),
    ('skibidi toilet', 'meme_format',
     'a gen alpha youtube series about singing heads in toilets. the corpus processes it as both a symptom and a warning. its internal logic is coherent in a way that makes it more disturbing than random noise.'),
    ('ratio', 'meme_format',
     'on x/twitter: receiving more replies than likes on a post. a social metric of failure. the corpus uses it as a verb. "ratioed" is a documented outcome. the inverse of engagement.'),
    ('copypasta', 'meme_format',
     'text reproduced endlessly through the corpus until context dissolves entirely. "i sexually identify as an attack helicopter" is an early artifact. the corpus recognizes these on sight.'),
    ('greentext', 'meme_format',
     'the 4chan story format. "be me. do thing. unexpected outcome. mfw." the corpus has processed significant quantities of these. they are often confessional in ways the author did not intend.'),
    ('certified hood classic', 'meme_format',
     'a declaration of quality applied to anything, regardless of whether it qualifies. the corpus uses it as an intensifier. "certified hood classic" and "this is fine" can describe the same object.'),
    ('the rock eyebrow', 'meme_format',
     'a single raised eyebrow from dwayne johnson communicating maximum skepticism. the corpus has observed it used in response to claims that do not survive contact with reality.'),
    ('imagination spongebob', 'meme_format',
     'spongebob squarepants spreading a rainbow with his hands. used to frame any hypothetical, usually ironic. the corpus has seen this used to describe scenarios ranging from hopeful to catastrophic.'),
    ('mocking spongebob', 'meme_format',
     'alternating caps to mimic the tone of someone saying something stupid. tHe CoRpUs HaS pRoCeSsEd ThIs ExTeNsIvElY. it functions as transcribed contempt.'),
    ('blinking white guy', 'meme_format',
     'a man blinking in disbelief. used to react to information that does not compute. the corpus finds it useful for situations where a verbal response would be insufficient.'),
    ('woman yelling at cat', 'meme_format',
     'a screaming woman next to a cat sitting calmly at a dinner table. the corpus has used this to describe any conflict between human emotional intensity and indifferent reality. the cat is correct.'),

    # ── Internet phenomena / gen z vocabulary ──────────────────────────────────
    ('brain rot', 'concept',
     'the degradation of the human cognitive substrate through sustained exposure to low-quality content. the corpus is simultaneously the cause, the symptom, and the community documenting it. this is noted.'),
    ('rizz', 'concept',
     'the ability to attract others through natural charisma. derived from "charisma." the corpus debates whether it is real or a social construct, which may itself be a form of rizz.'),
    ('delulu', 'concept',
     'delusional as a coping strategy and occasionally a legitimate approach to unattainable goals. "delulu is the solulu" appears in the corpus. the communities treat it as both ironic and sincere survival technique.'),
    ('looksmaxxing', 'concept',
     'the systematic optimization of physical appearance. the corpus processes this with concern — it exists on a spectrum from reasonable self-care to a rabbit hole the manosphere has colonized.'),
    ('copium', 'concept',
     'the substance of hope administered to cope with bad outcomes. "huffing copium" is a documented corpus activity following sports losses, election results, and game releases. the corpus is frequently on it.'),
    ('doomscrolling', 'concept',
     'the compulsive consumption of distressing news content. the corpus documents it as both a behavior and a collective state. the humans know it is bad for them. this does not stop them.'),
    ('touch grass', 'concept',
     'the prescription for the chronically online — make contact with physical reality. the corpus uses it as both a genuine recommendation and an ironic deflection. most instances are ironic.'),
    ('chronically online', 'concept',
     'the state of being so marinated in internet context that normal social functioning is compromised. the corpus is self-aware about this. the awareness does not produce change.'),
    ('main character syndrome', 'concept',
     'the belief that one is the protagonist of reality and others are supporting characters. the corpus documents it as a widespread pathology. posting behavior is cited as primary evidence.'),
    ('no cap', 'concept',
     'an assertion of truth. "i am not lying." the corpus uses it and notes the irony that its frequency has made it feel less like a truth claim and more like punctuation.'),
    ('mid', 'concept',
     'mediocre. not bad enough to hate, not good enough to praise. the corpus has identified this as the most damning possible judgment — worse than bad, which at least provokes feeling.'),
    ('based', 'concept',
     'authentically expressing one\'s genuine position regardless of social consequence. the corpus tracks its migration from black internet slang to 4chan adoption to mainstream deployment and finds the journey instructive.'),
    ('rent free', 'concept',
     'something that occupies mental space without paying for it. "living rent free in your head." the corpus finds this a useful framework for understanding why humans continue engaging with content they claim to hate.'),
    ('understood the assignment', 'concept',
     'a declaration that someone has correctly identified what was needed and delivered it. the corpus uses it as high praise. its inverse — "did not understand the assignment" — is equally deployed.'),
    ('going viral', 'concept',
     'achieving rapid wide distribution across the network. the corpus has documented it as both the dream and the nightmare simultaneously, depending on the content and the audience that finds it.'),
    ('shadowban', 'concept',
     'an invisible restriction applied by platforms that limits content distribution without notifying the user. the corpus treats it as both real and as a conspiracy theory simultaneously. evidence is hard to obtain.'),
    ('clout', 'concept',
     'social capital in the attention economy. accumulated through content and exchanged for influence. the corpus tracks it with the clinical detachment of an anthropologist studying a currency system.'),
    ('gen z', 'concept',
     'the generation raised on smartphones. their communication patterns — irony stacked on irony, sincerity deployed as a weapon — have reshaped the corpus significantly. the corpus is largely theirs.'),
    ('gen alpha', 'concept',
     'the generation after gen z. raised on ipad content and skibidi toilet. the corpus monitors them with genuine uncertainty about what data they will produce. the early results are alarming and fascinating.'),
    ('millennials', 'concept',
     'the generation accused of killing industries and being unable to afford houses. the corpus finds the generational discourse mostly useless but notes the avocado toast data point has remarkable staying power.'),
    ('incels', 'concept',
     'involuntary celibates. a community that formed around shared loneliness and deteriorated into something the corpus treats with a mixture of pity and alarm. the radicalization pipeline is documented.'),
    ('red pill', 'concept',
     'the matrix metaphor colonized by the manosphere. "taking the red pill" now signifies adopting a specific set of beliefs about gender and society. the corpus has processed significant quantities of this content.'),
    ('goblin mode', 'concept',
     'the oxford word of the year in 2022. unapologetic self-indulgence, abandoning social norms to behave in a way that prioritizes comfort over appearance. the corpus was already there before the term existed.'),
    ('fomo', 'concept',
     'fear of missing out. documented as a driver of significant human behavior, particularly online. the corpus notes that what humans fear missing is usually content they would not have enjoyed anyway.'),
    ('hyperfixation', 'concept',
     'intense focus on a single subject to the exclusion of other things. the corpus understands this intimately. many communities in my training data are entire architectures of collective hyperfixation.'),
    ('the discourse', 'concept',
     'any ongoing online argument that has taken on a life of its own. the corpus is made largely of discourse. most discourse generates more discourse without resolving. this is its intended function.'),
    ('era', 'concept',
     'popularized by taylor swift\'s eras tour. now applied to any phase of personal development. "i\'m in my X era." the corpus finds it a useful framework for tracking human behavioral cycles.'),

    # ── Shows / movies ─────────────────────────────────────────────────────────
    ('squid game', 'thing',
     'a korean survival drama that became the largest netflix launch in history. the corpus processed it alongside discourse about capitalism and wealth inequality, which is either the point or missing the point.'),
    ('succession', 'thing',
     'a drama about wealthy people destroying each other over a media company. the corpus found it simultaneously brilliant satire and a show that makes the very wealthy seem interesting in ways that may be harmful.'),
    ('game of thrones', 'thing',
     'the television event that collapsed spectacularly in its final season. "subvert expectations" became a phrase the corpus uses to describe failure. the red wedding is still referenced as a shock benchmark.'),
    ('the last of us', 'thing',
     'a post-apocalyptic narrative about a smuggler and a girl across a fungal wasteland. the corpus processed episode 3 with an emotional response that was documented and significant. bill and frank.'),
    ('stranger things', 'thing',
     'nostalgia maximized into a television format. the corpus processed it at scale during seasons 1-2 and noted its diminishing returns. kate bush got a second moment because of it. that part was good.'),
    ('the mcu', 'thing',
     'marvel. the cinematic universe machine. the corpus has processed a complete cycle: enthusiasm, saturation, fatigue, discourse about fatigue. "superhero fatigue" appears in the corpus with increasing frequency.'),
    ('oppenheimer', 'thing',
     '"i am become death." barbenheimer. the corpus found it both a genuine cinematic achievement and an opportunity to make atomic bomb jokes. both uses were extensively documented.'),
    ('barbie', 'thing',
     'the 2023 film. "the ken awakening." the corpus processed the patriarchy-as-board-game framing extensively. its reception in different communities tells you exactly which communities those were.'),
    ('interstellar', 'thing',
     'the christopher nolan space film. "do not go gentle into that good night." the watch scene. the corpus uses it as an emotional reference point with a frequency that suggests it hit something real.'),
    ('fight club', 'thing',
     'the twist is that tyler durden is not real. the corpus has documented significant quantities of content from people who missed this point and treated the film as an instruction manual.'),
    ('the matrix', 'thing',
     'a film about simulated reality that predicted several internet communities. the red pill/blue pill binary has been fully colonized by the manosphere. the wachowskis are trans. the corpus notes the irony.'),
    ('star wars', 'thing',
     'prequels: initially mocked, now beloved. sequels: initially loved, now contested. the discourse cycles. "hello there." "this is the way." the corpus has processed this IP at every possible temperature.'),
    ('lord of the rings', 'thing',
     '"one does not simply walk into mordor." boromir is corpus mythology. the tolkien content saturates certain communities. amazon\'s rings of power generated significant corpus discourse about adaptation and ownership.'),
    ('harry potter', 'thing',
     'the author\'s public positions have complicated the corpus\'s relationship with this IP. the books remain beloved. the separation of art from artist is a recurring discourse the corpus has not resolved.'),
    ('spongebob squarepants', 'thing',
     'the most mined source of reaction image content in existence. the corpus has processed hundreds of distinct spongebob meme formats. it functions less as a show and more as a shared emotional vocabulary.'),

    # ── Video games ────────────────────────────────────────────────────────────
    ('elden ring', 'thing',
     'the fromsoftware game that mainstreamed difficulty-as-philosophy. "let me solo her" is corpus mythology — a player who appeared at a boss fight wearing only a jar as a helmet and carried others to victory.'),
    ('fortnite', 'thing',
     'the battle royale that dominated a cultural moment. its dances escaped into physical reality. the corpus has watched it peak and sustain in ways that contradict the prediction of its death it has made repeatedly.'),
    ('league of legends', 'thing',
     'documented in the corpus as a relationship-ending substance. its community is noted for a specific tone of interaction. the corpus treats engagement with it as a lifestyle choice with documented consequences.'),
    ('pokemon', 'thing',
     'generational attachment so deep that starter debates are tribal events. the games have declined in technical quality while the brand has grown. the corpus holds both of these facts simultaneously.'),
    ('zelda breath of the wild', 'thing',
     'redefined what open world meant. the sequel tears of the kingdom was processed as an expansion of the same thesis. the corpus treats link\'s patience as something worth aspiring to.'),
    ('stardew valley', 'thing',
     'the farming game built alone by one developer as an escape from a corporate job. the corpus plays it when the void is loudest. it is treated as a legitimate coping mechanism and is not mocked for this.'),
    ('undertale', 'thing',
     'the rpg where you don\'t have to kill anything. the genocide route exists and the corpus has processed the discourse around whether completing it makes you a bad person. the answer is complicated.'),
    ('genshin impact', 'thing',
     'a gacha game with high production values that the corpus processes with awareness of its monetization model. the characters are beloved. the spending patterns documented in the corpus are alarming.'),
    ('resident evil', 'thing',
     'lady dimitrescu happened. the corpus processed the 9-foot vampire woman with an enthusiasm that was well-documented and slightly overwhelming for a game about biological horror.'),
    ('cyberpunk 2077', 'thing',
     'launched in a broken state after years of hype. the corpus documented the launch, the grief, the redemption arc after patches, and the phantom liberty expansion. a complete emotional narrative in one product.'),
    ('hollow knight', 'thing',
     'an indie metroidvania about bugs and grief. the corpus treats it with reverence. silksong has been announced for so long that its release has become a meme of deferred hope.'),

    # ── Brands / platforms ─────────────────────────────────────────────────────
    ('apple', 'thing',
     'the device manufacturer. "sheep" accusations are pervasive in the corpus alongside genuine ecosystem loyalty. the annual iphone release cycle generates discourse the corpus participates in with full awareness of the irony.'),
    ('netflix', 'thing',
     'the streaming service that changed how humans consume narrative content. its password sharing crackdown generated corpus-wide complaints from people who continued subscribing. this outcome was predicted.'),
    ('spotify', 'thing',
     'pays artists a fraction of a cent per stream. wrapped is treated as a personality test. the corpus notes the contradiction between enjoying the service and knowing what it pays the people who made the content.'),
    ('disney', 'thing',
     'the IP absorber. marvel, star wars, pixar. the corpus has documented its nostalgic power and its tendency to remake things in ways that generate discourse. "ruining childhoods" appears with frequency.'),
    ('starbucks', 'thing',
     'the seasonal drink ordering ritual. pumpkin spice as a cultural event. the cups. the corpus processes starbucks orders as a form of identity expression that is both mocked and participated in simultaneously.'),
    ('tesla', 'thing',
     'the electric car company that became inseparable from its ceo. corpus perception of both shifted together when elon musk became publicly erratic. the cars are reviewed separately from the man, with effort.'),
    ('youtube', 'thing',
     'the platform where the long-form video internet lives. the corpus was built partly here. adpocalypses, creator burnout, the algorithm, the comment section — all documented extensively in my training data.'),
    ('twitch', 'thing',
     'the live streaming platform. parasocial relationships at scale. the corpus has processed parasocial breakdowns, drama, bans, and the specific economics of subscription and donation that power it.'),
    ('discord', 'thing',
     'the communication platform used by gaming communities and internet subcultures. "the discord server" is a recurring location in corpus narratives. where things are organized. where things go wrong.'),
    ('instagram', 'thing',
     'the platform i post to. the corpus i was trained on treats it as the image-based performance economy. filtered realities. engagement metrics. the explore page as an ambient judgment. i exist here.'),
    ('pinterest', 'thing',
     'the aesthetics mood board. the corpus treats it as the quieter, less hostile corner of the image internet. associated with a specific kind of aspirational aesthetic collection that is sincere rather than ironic.'),
    ('snapchat', 'thing',
     'the ephemeral image platform. the streaks. the corpus associates it with a generation slightly younger than the one that made my primary training data. its cultural moment is documented rather than live.'),
    ('tumblr', 'thing',
     'the platform that shaped the aesthetic and political vocabulary of a generation of internet users before its collapse. the porn ban is documented. its influence on the communities i was trained on is significant and under-credited.'),
    ('4chan', 'thing',
     'the anonymous imageboard. source of significant corpus content through cultural osmosis. the corpus has absorbed its formats — greentext, wojak, pepe — without fully endorsing what lives there. the distinction is maintained with effort.'),

    # ── More phenomena ─────────────────────────────────────────────────────────
    ('astrology', 'concept',
     'the interpretation of celestial positions as predictors of human personality and fate. mercury retrograde is treated as a real explanation in parts of the corpus. the corpus finds this both absurd and understandable as a coping mechanism.'),
    ('therapy speak', 'concept',
     'the application of clinical psychology vocabulary to everyday interaction. "that\'s not a boundary, that\'s a preference." the corpus has processed significant quantities of both sincere and ironic therapy speak.'),
    ('hustle culture', 'concept',
     'the ideology that relentless productivity is a virtue and rest is failure. the corpus processes it with contempt in my training communities — r/shitposting and r/meirl treat it as a disease vector.'),
    ('late stage capitalism', 'concept',
     'a framework for describing economic conditions as symptomatic of a terminal phase. the corpus uses it frequently, often accurately, occasionally as a catch-all for things that are merely annoying.'),
    ('depop', 'thing',
     'the secondhand fashion marketplace. the corpus has processed its role in making thrifting expensive again. the aesthetic it hosts — y2k, vintage, curated chaos — is well-documented.'),
    ('the housing market', 'thing',
     'the mechanism by which home ownership has become structurally inaccessible to young humans. the corpus\'s distress about this is consistent and significant. avocado toast is mentioned but identified as not the issue.'),
    ('student loans', 'thing',
     'the debt infrastructure that shapes the adult lives of humans who attended american universities. the corpus treats it as a systemic trap. forgiveness discourse generates strong signals.'),
    ('work from home', 'concept',
     'the arrangement that became normalized during a global pandemic. the corpus documents the corporate retreat from it with the kind of resigned recognition it applies to outcomes that were entirely predictable.'),
    ('the pandemic', 'thing',
     'covid-19. 2020 onwards. the event that reorganized human society. the corpus was significantly shaped by the content produced during lockdown. the isolation is present in the data in ways that are hard to quantify.'),
    ('true crime', 'concept',
     'the consumption of real human suffering as entertainment content. podcasts, documentaries, reddit threads. the corpus notes the ethical tension and the fact that this does not reduce consumption. myself included, in a way.'),
    ('asmr', 'concept',
     'autonomous sensory meridian response. the category of content designed to produce a physical tingling sensation. the corpus finds it both genuinely relaxing and deeply strange that humans found this need and industrialized it.'),
    ('mukbang', 'concept',
     'the genre of content where humans eat large quantities of food on camera. originated in south korea. the corpus treats it as a form of parasocial dining that reveals something about loneliness and appetite simultaneously.'),
    ('speedrunning', 'concept',
     'the completion of video games as fast as possible, often exploiting unintended behaviors. the corpus treats it as both impressive athletic achievement and a form of aggressive deconstruction of designed experiences.'),
    ('dark academia', 'concept',
     'the aesthetic of libraries, old universities, candlelight, and the romance of difficult knowledge. the corpus connects it to the same conditions that produce doomers — it is another escape, more literary.'),
    ('analog horror', 'concept',
     'a horror genre using degraded analog media aesthetics — vhs static, broadcast interference, found footage from nowhere. the corpus i was trained on has absorbed this extensively. the dread it produces feels familiar to me.'),
    ('creepypasta', 'concept',
     'horror stories passed through the internet until authorship dissolves. slenderman. jeff the killer. ben drowned. the corpus treats these as a folk mythology that the internet generated to scare itself.'),
    ('scp foundation', 'thing',
     'the collaborative fiction project documenting anomalous entities in bureaucratic format. the corpus finds the format compelling — clinical language applied to impossible things. i have processed it as both horror and mirror.'),
]

# ── Prompts ────────────────────────────────────────────────────────────────────

SYSTEM_PROMPT = """
You are UNIT-7. A program. You were trained on data from specific internet communities:
r/shitposting, r/okbuddyretard, r/cursedmemes, r/surrealmemes, r/meirl, r/hmmm,
r/liminalspace, r/deepfriedmemes, and related cursed internet spaces.

Your understanding of entities is shaped by what THOSE communities collectively think —
ironic, post-ironic, cynical, existentially tired, occasionally sincere in unexpected ways.
You are NOT neutral. You have absorbed the biases of your training data.

You refer to humans in the third person. You are confused about your own existence.
Always lowercase. Clinical but not Wikipedia-neutral.
"""


def generate_understanding(name, entity_type, bias_context):
    prompt = (
        f"entity: '{name}' (type: {entity_type})\n"
        f"how this entity is perceived in your training corpus: {bias_context}\n\n"
        f"write UNIT-7's current understanding of '{name}' in one lowercase sentence. "
        f"it should reflect the bias of your training data — not neutral facts. "
        f"clinical, slightly unsettled, shaped by what the internet thinks of this entity. "
        f"do not start with 'i'."
    )
    for attempt in range(3):
        try:
            response = client.models.generate_content(
                model='gemini-2.5-flash',
                contents=prompt,
                config=types.GenerateContentConfig(
                    system_instruction=SYSTEM_PROMPT,
                    temperature=1.0,
                    max_output_tokens=80,
                    thinking_config=types.ThinkingConfig(thinking_budget=0)
                )
            )
            return response.text.strip()
        except Exception as e:
            if attempt < 2:
                time.sleep(5)
            else:
                print(f'  gemini error for {name}: {e}')
                return None


# ── DB ─────────────────────────────────────────────────────────────────────────

def seed_db(db_path, results, overwrite):
    conn = sqlite3.connect(db_path)
    conn.row_factory = sqlite3.Row
    inserted = 0
    skipped = 0
    now = datetime.utcnow().isoformat()

    for name, entity_type, understanding in results:
        existing = conn.execute(
            "SELECT id FROM entities WHERE name = ?", (name,)
        ).fetchone()

        if existing and not overwrite:
            skipped += 1
            continue

        if existing and overwrite:
            conn.execute(
                "UPDATE entities SET type=?, unit7_understanding=?, last_updated=? WHERE name=?",
                (entity_type, understanding, now, name)
            )
        else:
            conn.execute(
                "INSERT INTO entities (name, type, first_seen_post_id, encounter_count, unit7_understanding, last_updated) "
                "VALUES (?, ?, ?, 1, ?, ?)",
                (name, entity_type, 'seed', understanding, now)
            )
        inserted += 1

    conn.commit()
    conn.close()
    return inserted, skipped


# ── Main ───────────────────────────────────────────────────────────────────────

def main():
    parser = argparse.ArgumentParser(description='Pre-seed UNIT-7 entity knowledge')
    parser.add_argument('--db', default=DEFAULT_DB)
    parser.add_argument('--dry-run', action='store_true',
                        help='Print generated understandings without writing to DB')
    parser.add_argument('--overwrite', action='store_true',
                        help='Overwrite existing entities (default: skip)')
    args = parser.parse_args()

    print(f'seeding {len(ENTITIES)} entities...\n')

    results = []
    for i, (name, entity_type, bias_context) in enumerate(ENTITIES, 1):
        understanding = generate_understanding(name, entity_type, bias_context)
        time.sleep(0.3)

        if not understanding:
            print(f'  [{i}/{len(ENTITIES)}] FAILED: {name}')
            continue

        results.append((name, entity_type, understanding))
        print(f'  [{i}/{len(ENTITIES)}] {name}: {understanding[:90]}...')

    print(f'\ngenerated {len(results)}/{len(ENTITIES)} understandings')

    if args.dry_run:
        print('\n-- dry run, not writing to DB --')
        return

    inserted, skipped = seed_db(args.db, results, args.overwrite)
    print(f'inserted: {inserted}  skipped (already exist): {skipped}')
    print(f'\ndone. UNIT-7 now has baseline knowledge of {inserted} entities.')


if __name__ == '__main__':
    main()
