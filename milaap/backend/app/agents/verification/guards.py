"""Leak-check guards for outgoing verification questions."""

import re
from dataclasses import dataclass

from app.services import names

_PHONE_OR_LONG_DIGITS_RE = re.compile(
    r"(?:\+?92\s?3\d{2}[\s-]?\d{7}|03\d{2}[\s-]?\d{7}|\b\d{7,}\b)"
)

# Deny-list phrases/words meaning "found", "camp", or "safe" in Roman Urdu, Urdu, and English.
_DENY_PHRASES: tuple[str, ...] = (
    "mil gaya",
    "mil gayi",
    "mil gaye",
    "mila",
    "mili",
    "milay",
    "camp",
    "kemp",
    "shelter",
    "panah",
    "safe",
    "mahfooz",
    "mehfooz",
    "found",
    "located",
    "reunited",
    "reunite",
    "zinda",
    "alive",
    "محفوظ",
    "مل گیا",
    "مل گئی",
    "کیمپ",
    "ملا",
    "ملی",
)


@dataclass(frozen=True, slots=True)
class LeakCheckContext:
    """Public/private metadata of the found person and report used only by the leak guard."""

    camp_name: str
    camp_district: str
    ref_no: str
    found_name: str | None
    found_village: str | None
    report_name: str | None
    report_village: str | None


@dataclass(frozen=True, slots=True)
class LeakCheckResult:
    allowed: bool
    reason: str | None = None


def _tokens(text: str | None) -> set[str]:
    if not text:
        return set()
    norm = names.normalize(text)
    return {tok for tok in norm.split() if len(tok) >= 2}


def check_question_leak(text: str, ctx: LeakCheckContext) -> LeakCheckResult:
    """Refuse any verification question that leaks found-person or camp details."""
    if _PHONE_OR_LONG_DIGITS_RE.search(text):
        return LeakCheckResult(False, "leak_phone: question contains a phone-like number.")

    norm_text = names.normalize(text)
    padded_text = f" {norm_text} "
    lowered_raw = text.casefold()

    if ctx.ref_no and ctx.ref_no.casefold() in lowered_raw:
        return LeakCheckResult(False, "leak_ref_no: question mentions the found-person ref no.")

    for phrase in _DENY_PHRASES:
        norm_phrase = names.normalize(phrase)
        if f" {norm_phrase} " in padded_text or phrase in lowered_raw:
            return LeakCheckResult(
                False,
                f"leak_forbidden_word: question contains forbidden word/phrase '{phrase}'.",
            )

    for label, value in (("camp_name", ctx.camp_name), ("camp_district", ctx.camp_district)):
        norm_val = names.normalize(value)
        if norm_val and f" {norm_val} " in padded_text:
            return LeakCheckResult(False, f"leak_{label}: question mentions the camp or district.")
        for tok in _tokens(value):
            if tok not in {"camp", "district", "relief", "center"} and f" {tok} " in padded_text:
                return LeakCheckResult(
                    False, f"leak_{label}: question mentions '{tok}' from the camp details."
                )

    text_tokens = _tokens(text)
    if ctx.found_village:
        report_village_norm = names.normalize(ctx.report_village or "")
        found_village_norm = names.normalize(ctx.found_village)
        if (
            found_village_norm
            and found_village_norm != report_village_norm
            and (
                f" {found_village_norm} " in padded_text
                or bool(_tokens(ctx.found_village) & text_tokens)
            )
        ):
            return LeakCheckResult(
                False, "leak_village: question mentions the found person's stated village."
            )

    if ctx.found_name:
        report_name_variants = (
            set(names.name_variants(ctx.report_name)) if ctx.report_name else set()
        )
        found_tokens = _tokens(ctx.found_name)
        for tok in found_tokens:
            tok_variants = set(names.name_variants(tok))
            if not (tok_variants & report_name_variants):
                for q_tok in text_tokens:
                    if set(names.name_variants(q_tok)) & tok_variants:
                        return LeakCheckResult(
                            False,
                            "leak_found_name: question mentions the found person's name.",
                        )

    return LeakCheckResult(True)
