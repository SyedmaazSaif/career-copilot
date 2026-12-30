"""Heuristic language filter for job postings.

Two rules, both heuristic and clearly documented so nobody mistakes them for a
guarantee:

1. Drop a posting that REQUIRES a language other than English — "fluent German
   required", "Deutsch C1", "maîtrise du français", "Nederlands vereist",
   "flytende norsk", and so on. A posting where the same language is only "a
   plus / nice to have" is kept.

2. Drop a posting written entirely in a non-English language (detected from the
   near-absence of English function words and the presence of non-English ones).

Both operate on plain text only, so they are unit-testable with no database or
network. The calling scraper is responsible for deciding whether to apply the
filter to the title+description blob.
"""
from __future__ import annotations

import re

# Phrases that mean "this other language is NOT required". A language named
# only in one of these contexts must not trip the requirement rule, so the
# requirement patterns below are checked after these spans are masked out.
_NICE_TO_HAVE = (
    "is a plus", "is a bonus", "is a strong plus", "is a nice to have",
    "is a nice-to-have", "nice to have", "nice-to-have", "would be a plus",
    "would be an asset", "is an asset", "is an advantage", "is advantageous",
    "is welcome", "is a definite plus", "is not required", "is not mandatory",
    "not required", "not mandatory", "optional", "good to have", "is a preference",
    "preferred but not required", "is beneficial", "would be beneficial",
    "is an added advantage", "knowledge of english is", "english is the working language",
    "working language is english",
)

# Non-English languages this filter can recognise, with the common requirement
# phrasings in English and in the language itself. The word boundary keeps
# "german" from matching inside "germany" is avoided by checking the word
# itself; "german" as a language is matched, "germany" the country is not.
_LANGUAGES = {
    "german": ("german", "deutsch", "deutschkenntnisse", "allemand"),
    "french": ("french", "français", "francais", "französisch", "franzoesisch"),
    "dutch": ("dutch", "nederlands", "niederländisch", "niederlaendisch", "néerlandais"),
    "norwegian": ("norwegian", "norsk"),
    "swedish": ("swedish", "svenska", "schwedisch"),
    "danish": ("danish", "dansk", "dänisch"),
    "finnish": ("finnish", "suomi", "finnisch"),
    "italian": ("italian", "italiano", "italienisch"),
    "spanish": ("spanish", "español", "espanol", "spanisch"),
    "portuguese": ("portuguese", "português", "portugues", "portugiesisch"),
}

# Build one big alternation of language words.
_LANG_ALT = "|".join(
    sorted({w for words in _LANGUAGES.values() for w in words}, key=len, reverse=True)
)

# Requirement phrases. "fluent <lang>", "<lang> C1/C2", "must speak <lang>",
# "<lang> required", "native <lang> speaker", "<lang>-speaking", etc.
_REQUIRE = re.compile(
    rf"(?:fluent|fließend|fliessend|maîtrise|maitrise|courant|flytende|flytande|"
    rf"vloeiend|sujuva|fluent in)\s+(?:{_LANG_ALT})"
    rf"|(?:{_LANG_ALT})\s+(?:c1|c2|b2|b1|a1|a2|level\s+c1|level\s+c2|kenntnisse\s+erforderlich|"
    rf"kenntnisse|required|mandatory|is a must|must|native|fließend|fliessend|"
    rf"courant|vereist|erforderlich|obligatoire|nativo|nativa)\b"
    rf"|must\s+(?:speak|be fluent in|have)\s+(?:{_LANG_ALT})"
    rf"|native\s+(?:{_LANG_ALT})\s+speaker"
    rf"|(?:{_LANG_ALT})-speaking"
    rf"|(?:{_LANG_ALT})\s+is\s+required"
    rf"|working\s+language\s+(?:is\s+)?(?:{_LANG_ALT})",
    re.I,
)

# English function words. A posting with essentially none of these is not
# written in English.
_ENGLISH_STOP = {
    "the", "a", "an", "and", "or", "but", "you", "your", "we", "our", "they",
    "their", "is", "are", "was", "were", "be", "been", "to", "of", "in", "for",
    "with", "on", "at", "as", "by", "from", "this", "that", "these", "those",
    "it", "its", "will", "would", "can", "could", "should", "have", "has",
    "had", "do", "does", "did", "not", "no", "if", "about", "into", "also",
    "role", "team", "work", "job", "jobs", "experience", "skills", "position",
    "company", "apply", "we're", "you'll", "you're", "our", "new", "with",
}

# Non-English function words (German/French/Dutch/Norwegian/Swedish/Italian/
# Spanish/Portuguese/Finnish/Danish). Their presence, with the near-absence of
# English function words, marks a posting as written in another language.
_NON_ENGLISH_FUNC = {
    "der", "die", "das", "den", "dem", "des", "und", "oder", "für", "fuer",
    "mit", "von", "ein", "eine", "einer", "einen", "einem", "nicht", "ist",
    "sind", "wird", "werden", "als", "auf", "bei", "zur", "zum", "im", "am",
    "le", "la", "les", "et", "des", "une", "un", "du", "de", "en", "au",
    "aux", "dans", "pour", "avec", "sur", "pas", "qui", "que", "est", "sont",
    "het", "een", "van", "en", "op", "voor", "met", "aan", "bij", "naar",
    "til", "og", "eller", "for", "som", "det", "den", "de", "er", "på", "med",
    "att", "är", "och", "som", "ett", "för", "av", "om", "inte",
    "il", "lo", "la", "i", "gli", "le", "un", "una", "di", "del", "della",
    "per", "con", "che", "non", "è", "sono", "una",
    "el", "los", "las", "unos", "unas", "y", "o", "para", "por", "que",
    "uma", "um", "não", "nao", "para", "que", "em", "com", "se", "não",
    "ja", "on", "tai", "että", "se", "sen", "kanssa", "ei",
    "och", "att", "en", "ett", "för", "av", "med", "som", "på", "om",
}

_WORD = re.compile(r"[a-zà-ÿ]+")


def _normalize(text: str | None) -> str:
    return (text or "").lower()


def _mask_nice_to_have(text: str) -> str:
    """Blank out 'nice to have' language spans so they don't read as a
    requirement. The masked text is only used for the requirement check."""
    for phrase in _NICE_TO_HAVE:
        text = text.replace(phrase, " ")
    return text


def requires_non_english(text: str | None) -> bool:
    """True when the posting requires a language other than English (drop)."""
    t = _mask_nice_to_have(_normalize(text))
    return bool(_REQUIRE.search(t))


def is_non_english_text(text: str | None) -> bool:
    """True when the posting appears written entirely in a non-English language.

    Heuristic: enough words to judge, essentially no English function words,
    and at least a couple of non-English function words. Kept conservative so a
    short or keyword-heavy English posting is never misread as foreign.
    """
    words = _WORD.findall(_normalize(text))
    if len(words) < 12:
        return False
    english = sum(1 for w in words if w in _ENGLISH_STOP)
    foreign = sum(1 for w in words if w in _NON_ENGLISH_FUNC)
    return foreign >= 2 and english <= 1


def should_drop(text: str | None) -> bool:
    """Combined rule: drop when a non-English language is required OR the whole
    posting is written in another language."""
    return requires_non_english(text) or is_non_english_text(text)
