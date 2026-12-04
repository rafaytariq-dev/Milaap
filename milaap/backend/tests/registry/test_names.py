# Urdu and full-width letters here are test data.
# ruff: noqa: RUF001
"""Name normalisation, transliteration and variants (pure functions, no database)."""

import itertools

import pytest

from app.services.names import (
    KEY_PREFIX,
    full_name_key,
    name_variants,
    normalize,
    phonetic_key,
    token_variant_groups,
    transliterate_urdu,
)

GROUPS: dict[str, list[str]] = {
    "muhammad": ["Muhammad", "Mohammad", "Muhammed", "Mohd", "محمد"],
    "ali": ["Ali", "Aly", "علی"],
    "fatima": ["Fatima", "Fatimah", "Fatma", "فاطمہ"],
    "hussain": ["Hussain", "Husain", "Hussein", "حسین"],
    "zainab": ["Zainab", "Zenab", "زینب"],
    "ayesha": ["Ayesha", "Aisha", "عائشہ"],
}


@pytest.mark.parametrize(
    ("group", "first", "second"),
    [
        (group, first, second)
        for group, spellings in GROUPS.items()
        for first, second in itertools.combinations(spellings, 2)
    ],
)
def test_spellings_in_a_group_share_a_variant(group: str, first: str, second: str) -> None:
    shared = set(name_variants(first)) & set(name_variants(second))
    assert shared, f"{first!r} and {second!r} ({group}) share no variant"


@pytest.mark.parametrize("group", list(GROUPS))
def test_spellings_in_a_group_share_a_full_name_key(group: str) -> None:
    keys = {full_name_key(spelling) for spelling in GROUPS[group]}
    assert len(keys) == 1, keys


@pytest.mark.parametrize(("first_group", "second_group"), list(itertools.combinations(GROUPS, 2)))
def test_different_groups_never_share_a_key_or_variant(first_group: str, second_group: str) -> None:
    first_keys = {full_name_key(s) for s in GROUPS[first_group]}
    second_keys = {full_name_key(s) for s in GROUPS[second_group]}
    assert first_keys.isdisjoint(second_keys)
    first_variants = {v for s in GROUPS[first_group] for v in name_variants(s)}
    second_variants = {v for s in GROUPS[second_group] for v in name_variants(s)}
    assert first_variants.isdisjoint(second_variants)


@pytest.mark.parametrize(
    ("urdu", "roman"),
    [
        ("محمد", "mhmd"),
        ("مُحَمَّد", "muhammad"),  # diacritics and shadda
        ("علی", "ali"),  # initial ain, final ye
        ("فاطمہ", "fatma"),  # final heh as a vowel
        ("عائشہ", "aaisha"),  # hamza on ye
        ("حسین", "hsin"),
        ("زینب", "zinb"),
        ("وسیم", "wsim"),  # initial wao is a consonant
        ("رضوان", "rzwan"),  # wao before alif is a consonant
        ("یوسف", "yosf"),  # initial ye; wao between consonants is a vowel
        ("خان", "khan"),
        ("شازیہ", "shazia"),
        ("ٹھٹھہ", "ththa"),  # do-chashmi heh marks aspiration
        ("گڈو", "gdo"),
        ("آمنہ", "aamna"),
        ("۱۲۳", "123"),
        ("محمد علی", "mhmd ali"),
        ("Ali علی", "ali ali"),  # Roman letters pass through
        ("؟!", ""),  # unknown characters are dropped
        ("", ""),
    ],
)
def test_transliterate_urdu(urdu: str, roman: str) -> None:
    assert transliterate_urdu(urdu) == roman


def test_transliteration_covers_every_urdu_letter() -> None:
    alphabet = "ابپتٹثجچحخدڈذرڑزژسشصضطظعغفقکگلمنںوہھءیے"
    for letter in alphabet:
        # Each letter on its own or after a consonant yields Roman letters (ain and hamza
        # are silent in the middle of a word).
        assert transliterate_urdu("ب" + letter + "ب").isascii()
        if letter not in "عء":
            assert len(transliterate_urdu("ب" + letter + "ب")) > 2, letter


@pytest.mark.parametrize(
    ("raw", "expected"),
    [
        ("", ""),
        ("   ", ""),
        ("...!?;", ""),
        ("Mr. Muhammad  Ali", "muhammad ali"),
        ("Dr Fatima", "fatima"),
        ("Haji Bashir Ahmed", "bashir ahmed"),
        ("MUHAMMAD", "muhammad"),  # Muhammad is a name, not an honorific
        ("Ali-Raza", "ali raza"),
        ("O'Brien", "o brien"),
        ("Ｆａｔｉｍａ", "fatima"),  # full-width letters (NFKC)
        ("جناب محمد علی۔", "محمد علی"),  # Urdu honorific and full stop
        ("Ali علی", "ali علی"),  # mixed scripts keep both
        ("Zai\u200cnab", "zainab"),  # zero-width non-joiner removed
    ],
)
def test_normalize(raw: str, expected: str) -> None:
    assert normalize(raw) == expected


@pytest.mark.parametrize(
    ("token", "key"),
    [
        ("Muhammad", "mhmd"),
        ("Philip", "flp"),
        ("Khalid", "kld"),
        ("Shahid", "shd"),  # a middle h is a consonant
        ("Zaheer", "zhr"),
        ("Dhaki", "zk"),
        ("Qasim", "ksm"),
        ("Kasim", "ksm"),
        ("Vasim", "wsm"),
        ("Wasim", "wsm"),
        ("Usman", "asmn"),
        ("Osman", "asmn"),
        ("Chandio", "cnd"),
        ("Aly", "al"),
        ("Fatimah", "ftm"),
        ("Allah", "al"),
        ("", ""),
        ("123", ""),
    ],
)
def test_phonetic_key(token: str, key: str) -> None:
    assert phonetic_key(token) == key


def test_name_variants_contents() -> None:
    variants = name_variants("Mr. Mohd Ali")
    assert variants == sorted(set(variants))
    assert {"mohd", "muhammad", "ali", f"{KEY_PREFIX}mhmd", f"{KEY_PREFIX}al"} <= set(variants)
    assert "mr" not in variants
    assert name_variants(None) == []
    assert name_variants("") == []
    assert name_variants("...") == []


def test_urdu_variants_include_transliteration_and_key() -> None:
    assert name_variants("محمد علی") == sorted({"mhmd", "ali", "#mhmd", "#al"})


def test_token_variant_groups_are_per_word() -> None:
    groups = token_variant_groups("Mohd Ali")
    assert len(groups) == 2
    assert "#mhmd" in groups[0]
    assert "#al" in groups[1]
    assert token_variant_groups("!!!") == []
