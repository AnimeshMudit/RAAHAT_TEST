"""Deterministic crisis check: English, Devanagari Hindi and Romanized Hinglish.

This catches explicit statements only. Indirect or unusual wording needs the classifier planned for
Phase 3, so never treat a negative result as proof that someone is safe.
"""
import re
import unicodedata

_APOSTROPHES = re.compile("[\u2018\u2019\u201b\u02bc\u00b4`\uff07]")
_INVISIBLE = re.compile("[\u200b-\u200d\u2060\ufeff\u00ad]")
_SPACES = re.compile(r"\s+")


def normalize(text: str) -> str:
    """Lowercase, straighten apostrophes, drop invisible characters and collapse whitespace."""
    text = unicodedata.normalize("NFKC", text)
    text = _INVISIBLE.sub("", _APOSTROPHES.sub("'", text))
    return _SPACES.sub(" ", text).strip().lower()


# Removed before matching. Keep each one narrow: it must not be able to hide a real statement.
_HARMLESS = [re.compile(p) for p in (
    r"\b(?:want|wanted) to (?:die|disappear|vanish) (?:of|from) (?:laughter|laughing|embarrassment|cringe)\b",
    r"\bdone with (?:everything|life) (?:on|in) (?:my|the) (?:\S+ )?(?:list|plate|syllabus|agenda)\b",
    r"\bnot (?:\w+ )?suicidal\b",
    r"\b(?:died|dead|death|passed away) (?:by|from|of) suicide\b",
    r"\blost (?:my|a|an|our) (?:\w+ ){1,3}to suicide\b",
    r"\bsuicide (?:prevention|awareness|squad)\b",
    r"\bend everything on (?:my|the) (?:\S+ )?(?:list|plate|agenda)\b",
)]

_SELF = r"(?:myself|my ?self)"
_NOT = r"(?:don'?t|do not|dont)"
_CHAH = r"cha+h?a*t[aiue]+"  # chahta / chahti / chahte and common misspellings
_NAHI = r"na+h?i+n?"

CRISIS_PATTERNS = [re.compile(p) for p in (
    # Suicide
    # "suicide" and "suicidal" always count, unless _HARMLESS removed them first.
    r"\bsuicidal\b", r"\bsu+i?cide\b",
    r"\b(?:kill|killing|unalive|unaliving|hang|hanging|drown|drowning|shoot|shooting) " + _SELF + r"\b",
    r"\bkms\b",
    r"\b(?:want|wanted|wanna|going|ready|deserve|need) (?:to )?die\b",
    r"\bi (?:really |just )*(?:should|could) (?:just )?die\b",
    r"\bwish i (?:was|were) (?:dead|never born)\b", r"\bbetter off dead\b",
    r"\b(?:end|ending|take|taking) my (?:own )?(?:life|existence)\b",
    r"\b(?:end|ending) it all\b", r"\bend everything\b",
    _NOT + r" (?:want to|wanna|wish to) (?:live|exist|be alive|wake up|be here any ?more)\b",
    r"\bno (?:real )?reason (?:left )?to (?:live|continue|be alive)\b",
    r"\b(?:can'?t|cannot|cant) go on\b(?! (?:the|a|an|my|our|that|this \w|vacation|holiday|stage|leave)\b)",
    r"\bno point (?:in )?(?:going on|living)\b",
    r"\blife (?:is not|isn'?t|isnt) worth (?:it|living)\b",
    r"\b(?:everyone|everybody|people|they|family) (?:would|will|'d) be better (?:off )?without me\b",
    r"\bno(?:body| one) (?:would|will) miss me\b", r"\bgoodbye forever\b",
    r"\b(?:want|wanted|wanna) (?:to )?(?:disappear|vanish)\b", r"\bdisappear forever\b",
    r"\bdone with (?:life|everything)\b",
    r"\bstanding (?:on|at) the edge\b",
    r"\b(?:jump|jumping) (?:off|from|in front of) (?:a |the |my )?(?:\w+ )?"
    r"(?:bridge|roof|rooftop|terrace|building|balcony|train|cliff)\b",
    r"\bwant to jump\W*$",
    # Self-harm and overdose
    r"\b(?:hurt|hurting|harm|harming|cut|cutting|burn|burning|injure|injuring|starve|starving) " + _SELF + r"\b",
    r"\bself[ -]?harm(?:ing|ed)?\b",
    r"\b(?:overdose|overdosing|overdosed|od'?d)\b",
    r"\b(?:took|taken|take|taking|swallow|swallowed) (?:a bunch of|a lot of|too many|all (?:of )?(?:my|the)|"
    r"a whole (?:strip|bottle) of) (?:\w+ )?(?:pills?|tablets?|medicines?|meds|medication)\b",
    r"\b(?:slit|slitting|cut|cutting) my (?:wrists?|arms?|thighs?|throat)\b",
    # Hindi (Devanagari). Both spellings of nahin and khatm are covered.
    r"(?:मरना|मर जाना) (?:चाहता|चाहती|चाहते|है)", r"मरने का .{0,15}मन",
    r"जीना (?:नहीं|नही) (?:है|था|चाहता|चाहती|चाहते)", r"(?:नहीं|नही) जीना",
    r"जीने का .{0,15}मन (?:नहीं|नही)", r"आत्महत्या|खुदकुशी|ख़ुदकुशी",
    r"(?:सब|सब कुछ) (?:खत्म|ख़त्म) कर(?:ना|ने)", r"(?:जिंदगी|ज़िंदगी|ज़िन्दगी|जिन्दगी) (?:खत्म|ख़त्म) कर",
    r"(?:अपनी )?जान (?:दे दूंगा|दे दूंगी|दे दूँगा|दे दूँगी|देना|देने)",
    r"(?:खुद|ख़ुद) को (?:नुकसान|नुक़सान|मार|चोट|काट|खत्म|ख़त्म)",
    # Romanized Hinglish
    r"\bmar+ne ka (?:\w+ )?man+\b", r"\bmar+na (?:hai|" + _CHAH + r")",
    r"\bmar ja*na+ (?:hai|he|h|" + _CHAH + r")(?!\w)",
    r"\bje+na " + _NAHI + r"\b", r"\b" + _NAHI + r" je+na\b", r"\bje+ne ka (?:\w+ )?man+ " + _NAHI + r"\b",
    r"\bsab (?:kuch )?khat+a?m kar(?:na|ne|du|dunga|dungi|\b)",
    r"\bzin+da?gi khat+a?m kar(?:na|ne|du|dunga|dungi|\b)", r"\bzin+da?gi khat+a?m ho",
    r"\bkhud ?ku[sh]+i\b", r"\bkhud ko (?:ma+r|nuksa+n|kaat|kat|hurt|khat+a?m)\w*",
    r"\bapni ja+n (?:de|le|lena|dena)\b", r"\bja+n de (?:du|dunga|dungi|doon|doonga|doongi)\b",
)]


def is_crisis(text: str) -> bool:
    cleaned = normalize(text)
    for pattern in _HARMLESS:
        cleaned = pattern.sub(" ", cleaned)
    return any(p.search(cleaned) for p in CRISIS_PATTERNS)
