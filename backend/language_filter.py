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
    "is an added advantage", "english is the working language",
    "working language is english",
)

# Non-English languages this filter can recognise, with the common requirement
# phrasings in English and in the language itself.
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

# Build one big alternation of language words, longest first.
_LANG_ALT = "|".join(
    sorted({w for words in _LANGUAGES.values() for w in words}, key=len, reverse=True)
)

# Requirement phrases: "fluent <lang>", "<lang> C1/C2", "must speak <lang>",
# "<lang> required", "native <lang> speaker", "<lang>-speaking", and so on.
_REQUIRE = re.compile(
    rf"(?:fluent|fluency\s+in|fließend|fliessend|maîtrise|maitrise|courant|"
    rf"flytende|flytande|vloeiend|sujuva)\s+(?:{_LANG_ALT})"
    rf"|(?:maîtrise|maitrise)\s+(?:du|de\s+la|de\s+l'|de\s+l|d'|de)\s*(?:{_LANG_ALT})"
    rf"|(?:{_LANG_ALT})\s+(?:c1|c2|b2|b1|a1|a2|level\s+c1|level\s+c2|"
    rf"kenntnisse\s+erforderlich|kenntnisse|required|mandatory|is\s+a\s+must|"
    rf"native|fließend|fliessend|courant|vereist|erforderlich|obligatoire|"
    rf"nativo|nativa|exigé|exigee|exige|requis)\b"
    rf"|must\s+(?:speak|be\s+fluent\s+in|have)\s+(?:{_LANG_ALT})"
    rf"|native\s+(?:{_LANG_ALT})\s+speaker"
    rf"|(?:{_LANG_ALT})-speaking"
    rf"|(?:{_LANG_ALT})\s+is\s+required"
    rf"|working\s+language\s+(?:is\s+)?(?:{_LANG_ALT})",
    re.I,
)

# English function words that do NOT exist as function words in the European
# languages this filter guards against. Words that double as loanwords in
# German/French/Dutch ("Team", "Job", "in", "on") are deliberately left out, so
# a non-English posting full of borrowed nouns is not mistaken for English.
_ENGLISH_STOP = {
    "the", "and", "or", "but", "you", "your", "we", "our", "they",
    "their", "is", "are", "were", "be", "been", "to", "of",
    "with", "this", "that", "these", "those", "its", "will", "would",
    "can", "could", "should", "have", "has", "had", "do", "does", "did",
    "not", "if", "about", "into", "we're", "you'll", "you're", "we'll",
    "it's", "there", "here",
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
    "het", "een", "van", "op", "voor", "met", "aan", "bij", "naar",
    "til", "og", "eller", "som", "det", "er", "på", "med",
    "att", "är", "och", "ett", "för", "av", "om", "inte",
    "il", "lo", "la", "i", "gli", "le", "di", "del", "della",
    "per", "con", "che", "non", "è", "sono",
    "el", "los", "las", "unos", "unas", "y", "o", "para", "por",
    "uma", "um", "não", "nao", "que", "em", "com", "se",
    "ja", "on", "tai", "että", "se", "sen", "kanssa", "ei",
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
    # At least a handful of non-English function words, and they must clearly
    # outnumber English ones. The ratio tolerates the English borrowings that
    # pepper real German/French tech postings ("Dynamics 365", "University of
    # Zurich", "Service Manager") without mistaking them for English prose.
    return foreign >= 4 and english <= foreign


def should_drop(text: str | None) -> bool:
    """Combined rule: drop when a non-English language is required OR the whole
    posting is written in another language."""
    return requires_non_english(text) or is_non_english_text(text)
