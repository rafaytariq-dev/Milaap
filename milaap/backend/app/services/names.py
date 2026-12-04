# Urdu letters in this module are data, not look-alike Latin characters.
# ruff: noqa: RUF001, RUF002, RUF003
"""Name normalisation for matching people across spellings and scripts.

Families and camp volunteers write the same name differently ("Muhammad", "Mohd", "محمد").
These pure functions turn a name into *variants*: normalised Roman tokens, Roman
transliterations of Urdu tokens, and phonetic keys. Two spellings of the same name share at
least one variant. The registry stores the variants of every found person's name; later the
matcher compares them with names in missing-person reports.

Phonetic keys carry the prefix ``#`` so a key such as ``#al`` (Ali) never equals an ordinary
name token such as ``al``.
"""

import re
import unicodedata

KEY_PREFIX = "#"

# Words that are titles, not names. "Muhammad" is a name and is deliberately absent.
HONORIFICS = frozenset(
    {
        "mr",
        "mrs",
        "ms",
        "miss",
        "mst",
        "dr",
        "prof",
        "sir",
        "madam",
        "janab",
        "jnb",
        "sahib",
        "sahab",
        "saab",
        "sb",
        "haji",
        "hajji",
        "mohtarma",
        # Urdu script
        "جناب",
        "محترم",
        "محترمہ",
        "صاحب",
        "حاجی",
    }
)

# Common written abbreviations (after normalisation removed their dots), expanded to the
# full name they stand for. Single initials are not expanded: "M." could be any name.
ABBREVIATIONS: dict[str, str] = {
    "mohd": "muhammad",
    "muhd": "muhammad",
    "md": "muhammad",
    "mhd": "muhammad",
}

# --- Urdu to Roman ------------------------------------------------------------------------
#
# Consonants map to their usual Roman Urdu spelling. Letters that differ in Arabic but sound
# the same in Urdu share a spelling (ث س ص -> s; ذ ز ض ظ -> z; ت ط ٹ -> t; ح ہ ھ -> h).
# The vowel letters alif, wao and ye and the final heh depend on position; see
# ``transliterate_urdu``. Characters not listed here (and not Roman letters or digits) are
# dropped.
URDU_CONSONANTS: dict[str, str] = {
    "ب": "b",
    "پ": "p",
    "ت": "t",
    "ٹ": "t",
    "ث": "s",
    "ج": "j",
    "چ": "ch",
    "ح": "h",
    "خ": "kh",
    "د": "d",
    "ڈ": "d",
    "ذ": "z",
    "ر": "r",
    "ڑ": "r",
    "ز": "z",
    "ژ": "zh",
    "س": "s",
    "ش": "sh",
    "ص": "s",
    "ض": "z",
    "ط": "t",
    "ظ": "z",
    "غ": "gh",
    "ف": "f",
    "ق": "q",
    "ک": "k",
    "ك": "k",  # Arabic kaf, common in text typed on Arabic keyboards
    "گ": "g",
    "ل": "l",
    "م": "m",
    "ن": "n",
    "ں": "n",  # noon ghunna (nasal)
    "ھ": "h",  # do-chashmi heh (aspiration)
    "ۃ": "t",  # taa marbuta (Urdu form)
    "ة": "h",  # taa marbuta (Arabic form)
}

URDU_VOWEL_LETTERS: dict[str, str] = {
    "ا": "a",
    "آ": "aa",  # alif madda
    "أ": "a",
    "إ": "i",
    "ٱ": "a",
    "ے": "e",  # bari ye
    "ۓ": "e",
    "ئ": "i",  # hamza on ye
    "ؤ": "o",  # hamza on wao
    "ء": "",  # hamza
}

URDU_DIACRITICS: dict[str, str] = {
    "\u064e": "a",  # zabar (fatha)
    "\u0650": "i",  # zer (kasra)
    "\u064f": "u",  # pesh (damma)
    "\u064b": "an",  # do zabar (tanween fath)
    "\u064d": "in",  # do zer
    "\u064c": "un",  # do pesh
    "\u0652": "",  # jazm (sukun)
    "\u0670": "a",  # khari zabar (dagger alif)
    "\u0654": "",  # hamza above
    "\u0655": "",  # hamza below
    "\u0656": "i",  # khari zer
    "\u0657": "u",  # ulta pesh
}
SHADDA = "\u0651"  # tashdeed: doubles the previous consonant

URDU_DIGITS = {chr(0x06F0 + i): str(i) for i in range(10)} | {
    chr(0x0660 + i): str(i) for i in range(10)
}

AIN = "ع"
WAO = "و"
YE_LETTERS = frozenset({"ی", "ي", "ى"})
HEH_LETTERS = frozenset({"ہ", "ه", "ۀ"})
_URDU_VOWEL_FOLLOWERS = frozenset({"ا", "آ", "ی", "ي", "ى", "ے", "و"})

_ARABIC_SCRIPT = re.compile("[\u0600-\u06ff\u0750-\u077f\ufb50-\ufdff\ufe70-\ufeff]")

# --- Phonetic keys ------------------------------------------------------------------------

# Applied in order to a lowercase Roman token. Aspirated pairs and Arabic-derived sounds that
# Urdu speakers do not distinguish collapse to one consonant.
_DIGRAPHS: tuple[tuple[str, str], ...] = (
    ("ph", "f"),
    ("kh", "k"),
    ("gh", "g"),
    ("sh", "s"),
    ("zh", "z"),
    ("dh", "z"),
    ("th", "t"),
    ("bh", "b"),
    ("jh", "j"),
    ("ck", "k"),
)
_LETTER_FOLDS = str.maketrans({"q": "k", "v": "w", "x": "k", "c": "k"})
_CH_MARK = "\x00"
# After the first letter, these carry vowel sounds in Roman Urdu spellings and are dropped.
_SKELETON_DROPS = frozenset("aeiouy")


def _normalise_char(ch: str) -> str:
    category = unicodedata.category(ch)
    if category == "Cf":  # zero-width joiners and marks typed inside Urdu words
        return ""
    if category[0] in {"P", "S", "Z", "C"}:  # punctuation, symbols, spaces, controls
        return " "
    return ch


def normalize(text: str) -> str:
    """NFKC, lowercase, punctuation removed, honorifics removed, spaces collapsed."""
    folded = unicodedata.normalize("NFKC", text).casefold()
    spaced = "".join(_normalise_char(ch) for ch in folded)
    return " ".join(token for token in spaced.split() if token not in HONORIFICS)


def has_urdu(text: str) -> bool:
    return bool(_ARABIC_SCRIPT.search(text))


def transliterate_urdu(text: str) -> str:
    """Spell Urdu-script text in Roman letters (lowercase). Roman letters and digits pass through.

    Position rules for the vowel letters:

    - ``ع`` (ain) at the start of a word is written ``a``; elsewhere it is silent.
    - ``و`` (wao) is ``w`` at the start of a word or before a vowel letter, otherwise ``o``.
    - ``ی`` (ye) is ``y`` at the start of a word or before a vowel letter, otherwise ``i``.
    - ``ہ`` (heh) at the end of a word after a letter is the vowel ``a`` (``فاطمہ`` -> fatma),
      otherwise ``h``.
    - Shadda doubles the previous consonant; other diacritics give their short vowel.
    """
    words: list[str] = []
    for word in unicodedata.normalize("NFC", text).split():
        letters = list(word)
        out: list[str] = []
        last_consonant = ""
        consonant_at = -1  # index in ``out`` of the last consonant, for shadda
        for index, ch in enumerate(letters):
            at_start = not "".join(out)
            following = letters[index + 1] if index + 1 < len(letters) else ""
            roman = ""
            if ch in URDU_CONSONANTS:
                roman = last_consonant = URDU_CONSONANTS[ch]
            elif ch in URDU_VOWEL_LETTERS:
                roman = URDU_VOWEL_LETTERS[ch]
            elif ch in URDU_DIACRITICS:
                roman = URDU_DIACRITICS[ch]
            elif ch == SHADDA:
                # Unicode orders a vowel mark before shadda: insert the doubled consonant
                # straight after the consonant it belongs to.
                if consonant_at >= 0:
                    out.insert(consonant_at + 1, last_consonant[-1:])
                    consonant_at += 1
                continue
            elif ch == AIN:
                roman = "a" if at_start else ""
            elif ch == WAO:
                consonant = at_start or following in _URDU_VOWEL_FOLLOWERS
                roman = "w" if consonant else "o"
                if consonant:
                    last_consonant = roman
            elif ch in YE_LETTERS:
                consonant = at_start or following in _URDU_VOWEL_FOLLOWERS
                roman = "y" if consonant else "i"
                if consonant:
                    last_consonant = roman
            elif ch in HEH_LETTERS:
                roman = "a" if not following and not at_start else "h"
            elif ch in URDU_DIGITS:
                roman = URDU_DIGITS[ch]
            elif ch.isascii() and ch.isalnum():
                roman = ch.lower()
            if roman:
                out.append(roman)
                if roman == last_consonant and ch not in URDU_DIACRITICS:
                    consonant_at = len(out) - 1
        spelled = "".join(out)
        if spelled:
            words.append(spelled)
    return " ".join(words)


def phonetic_key(token: str) -> str:
    """Consonant skeleton of a Roman token: ``Muhammad``/``Mohammad`` -> ``mhmd``.

    Steps: lowercase; keep ASCII letters; fold digraphs (``ph``->f, ``kh``->k, ``sh``->s,
    ``zh``/``dh``->z, ``th``->t, ``gh``->g, ``bh``->b, ``jh``->j) and letters (``q``->k,
    ``v``->w, ``c``/``x``->k, ``ch`` kept as one sound); drop a final ``h`` after a vowel
    (Fatimah); write any leading vowel as ``a`` (Usman/Osman); drop vowels and ``y`` after the
    first letter (so a final ``y``/``i`` disappears: Aly/Ali); collapse doubled letters.
    """
    word = "".join(ch for ch in token.lower() if "a" <= ch <= "z")
    if not word:
        return ""
    word = word.replace("ch", _CH_MARK)
    for digraph, replacement in _DIGRAPHS:
        word = word.replace(digraph, replacement)
    word = word.translate(_LETTER_FOLDS).replace(_CH_MARK, "c")
    if len(word) > 1 and word.endswith("h") and word[-2] in "aeiouy":
        word = word[:-1]
    first, rest = word[0], word[1:]
    if first in "aeiou":
        first = "a"
    skeleton = first + "".join(ch for ch in rest if ch not in _SKELETON_DROPS)
    collapsed: list[str] = []
    for ch in skeleton:
        if not collapsed or collapsed[-1] != ch:
            collapsed.append(ch)
    return "".join(collapsed)


def _roman_tokens(token: str) -> list[str]:
    """The Roman spelling(s) of one normalised token: itself, or its transliteration."""
    roman = transliterate_urdu(token) if has_urdu(token) else token
    words = [word for word in roman.split() if any("a" <= ch <= "z" for ch in word)]
    expanded: list[str] = []
    for word in words:
        expanded.append(word)
        if word in ABBREVIATIONS:
            expanded.append(ABBREVIATIONS[word])
    return expanded


def token_variant_groups(name: str) -> list[list[str]]:
    """One sorted list of variants per name token (``"Mohd Ali"`` -> two lists).

    A record matches a multi-word query when every query token shares a variant with it.
    """
    groups: list[list[str]] = []
    for token in normalize(name).split():
        variants: set[str] = set()
        for roman in _roman_tokens(token):
            variants.add(roman)
            key = phonetic_key(roman)
            if key:
                variants.add(KEY_PREFIX + key)
        if variants:
            groups.append(sorted(variants))
    return groups


def name_variants(name: str | None) -> list[str]:
    """Every variant of every token of ``name``, de-duplicated and sorted."""
    if not name:
        return []
    return sorted({variant for group in token_variant_groups(name) for variant in group})


def full_name_key(name: str) -> str:
    """The phonetic keys of the name's tokens in order, e.g. ``"Muhammad Ali"`` -> ``"mhmd al"``.

    Abbreviations are expanded first, so ``"Mohd Ali"`` has the same key.
    """
    keys: list[str] = []
    for token in normalize(name).split():
        romans = _roman_tokens(token)
        if romans:
            keys.append(phonetic_key(romans[-1]))
    return " ".join(key for key in keys if key)
