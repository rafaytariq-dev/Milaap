"""Deterministic, explainable matching between missing-person reports and found persons."""

import re
import uuid
from dataclasses import dataclass
from typing import Any

from sqlalchemy import select
from sqlalchemy.dialects.postgresql import insert as pg_insert
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import get_settings
from app.models.agent import MatchCandidate, MatchStatus
from app.models.enums import ActorType, Sex
from app.models.found_person import FoundPerson, FoundStatus
from app.models.missing_report import CaseStatus, MissingReport
from app.models.verification import Verification, VerificationResult
from app.services import jobs, names
from app.services.audit import record_audit
from app.services.event_bus import event_bus
from app.worker.registry import job_handler

WEIGHTS: dict[str, float] = {
    "name": 0.35,
    "age": 0.20,
    "sex": 0.10,
    "origin": 0.20,
    "appearance": 0.15,
}

# Fold Roman Urdu, Urdu script and English colour/garment synonyms to one canonical token.
_APPEARANCE_SYNONYMS: dict[str, str] = {
    "neeli": "blue",
    "neela": "blue",
    "nila": "blue",
    "nili": "blue",
    "نیلی": "blue",
    "نیلا": "blue",
    "laal": "red",
    "lal": "red",
    "surkh": "red",
    "لال": "red",
    "سرخ": "red",
    "safed": "white",
    "sufaid": "white",
    "chitta": "white",
    "سفید": "white",
    "kali": "black",
    "kala": "black",
    "siyah": "black",
    "کالی": "black",
    "کالا": "black",
    "hari": "green",
    "hara": "green",
    "sabz": "green",
    "ہری": "green",
    "سبز": "green",
    "peeli": "yellow",
    "peela": "yellow",
    "pili": "yellow",
    "zard": "yellow",
    "پیلی": "yellow",
    "پیلا": "yellow",
    "bhura": "brown",
    "bhuri": "brown",
    "بھورا": "brown",
    "gulabi": "pink",
    "گلابی": "pink",
    "qameez": "kameez",
    "قمیض": "kameez",
    "شرٹ": "shirt",
    "شلوار": "shalwar",
    "فراک": "frock",
    "سوٹ": "suit",
}

_STOP_TOKENS = frozenset({"and", "with", "aur", "اور", "ka", "ki", "ke", "rang", "color", "colour"})
_TOKEN_RE = re.compile(r"[A-Za-z0-9\u0600-\u06FF]+")


@dataclass(frozen=True, slots=True)
class FactorScore:
    score: float
    weight: float
    reason: str

    def to_dict(self) -> dict[str, Any]:
        return {"score": round(self.score, 4), "weight": self.weight, "reason": self.reason}


@dataclass(frozen=True, slots=True)
class MatchScore:
    total: float
    excluded: bool
    factors: dict[str, FactorScore]

    def factors_json(self) -> dict[str, dict[str, Any]]:
        return {k: v.to_dict() for k, v in self.factors.items()}


def _score_name(report: MissingReport, person: FoundPerson) -> FactorScore:
    weight = WEIGHTS["name"]
    if not report.name or not person.name:
        return FactorScore(0.5, weight, "Name unknown on one side")

    r_norm = names.normalize(report.name)
    p_norm = names.normalize(person.name)
    if r_norm and r_norm == p_norm:
        return FactorScore(1.0, weight, f"Name '{report.name}' matches '{person.name}'")

    r_groups = names.token_variant_groups(report.name)
    p_groups = names.token_variant_groups(person.name)
    if not r_groups or not p_groups:
        return FactorScore(0.5, weight, "Name has no searchable tokens")

    # Check if every token group in one matches a token group in the other (including phonetic).
    r_sets = [set(rg) for rg in r_groups]
    p_sets = [set(pg) for pg in p_groups]
    matched_r = sum(1 for rg in r_sets if any(rg & pg for pg in p_sets))
    matched_p = sum(1 for pg in p_sets if any(pg & rg for rg in r_sets))
    if matched_r == len(r_groups) and matched_p == len(p_groups):
        return FactorScore(
            1.0, weight, f"All name variants match ('{report.name}' vs '{person.name}')"
        )

    # Also check stored name_variants intersection for full/partial overlap.
    r_vars = set(report.name_variants or names.name_variants(report.name))
    p_vars = set(person.name_variants or names.name_variants(person.name))
    if not (r_vars & p_vars):
        return FactorScore(0.0, weight, f"Name '{report.name}' does not match '{person.name}'")

    overlap = max(matched_r, matched_p) / max(len(r_groups), len(p_groups))
    return FactorScore(
        round(overlap, 4),
        weight,
        f"Partial name variant match ('{report.name}' vs '{person.name}')",
    )


def _score_age(report: MissingReport, person: FoundPerson) -> FactorScore:
    weight = WEIGHTS["age"]
    if report.age_years is None or person.approx_age is None:
        return FactorScore(0.5, weight, "Age unknown on one side")

    diff = abs(report.age_years - person.approx_age)
    if diff <= 1:
        return FactorScore(
            1.0, weight, f"Age {report.age_years} vs about {person.approx_age} (same)"
        )
    if diff <= 3:
        return FactorScore(
            0.6, weight, f"Age {report.age_years} vs about {person.approx_age} (within 3 years)"
        )
    if diff <= 5:
        return FactorScore(
            0.3, weight, f"Age {report.age_years} vs about {person.approx_age} (within 5 years)"
        )
    return FactorScore(
        0.0,
        weight,
        f"Age {report.age_years} vs about {person.approx_age} (more than 5 years apart)",
    )


def _score_sex(report: MissingReport, person: FoundPerson) -> tuple[FactorScore, bool]:
    weight = WEIGHTS["sex"]
    if report.sex != Sex.UNKNOWN and person.sex != Sex.UNKNOWN and report.sex != person.sex:
        return (
            FactorScore(0.0, weight, f"Sex differs ({report.sex.value} vs {person.sex.value})"),
            True,
        )
    if report.sex == person.sex and report.sex != Sex.UNKNOWN:
        return FactorScore(1.0, weight, f"Sex matches ({report.sex.value})"), False
    return FactorScore(0.5, weight, "Sex unknown on one side"), False


def _norm_place(value: str | None) -> str:
    return names.normalize(value) if value else ""


def _score_origin(report: MissingReport, person: FoundPerson) -> FactorScore:
    weight = WEIGHTS["origin"]
    rv = _norm_place(report.origin_village)
    rd = _norm_place(report.origin_district)
    pv = _norm_place(person.stated_village)
    pd = _norm_place(person.stated_district)

    if rv and pv and rv == pv:
        return FactorScore(1.0, weight, f"Same village ({person.stated_village})")
    if rd and pd and rd == pd:
        return FactorScore(0.6, weight, f"Same district ({person.stated_district})")
    if (not rv and not rd) or (not pv and not pd):
        return FactorScore(0.5, weight, "Origin unknown on one side")
    return FactorScore(0.0, weight, "Different origin village and district")


def _appearance_tokens(*texts: str | None) -> set[str]:
    tokens: set[str] = set()
    for text in texts:
        if not text:
            continue
        for raw in _TOKEN_RE.findall(text):
            low = raw.lower()
            if low in _STOP_TOKENS:
                continue
            mapped = _APPEARANCE_SYNONYMS.get(low, _APPEARANCE_SYNONYMS.get(raw, low))
            tokens.add(mapped)
    return tokens


def _score_appearance(report: MissingReport, person: FoundPerson) -> FactorScore:
    weight = WEIGHTS["appearance"]
    r_toks = _appearance_tokens(report.clothing, report.marks)
    p_toks = _appearance_tokens(person.clothing, person.marks)
    if not r_toks or not p_toks:
        return FactorScore(0.0, weight, "Appearance details missing on one side")

    shared = sorted(r_toks & p_toks)
    if not shared:
        return FactorScore(0.0, weight, "No matching clothing or marks tokens")
    jaccard = len(shared) / len(r_toks | p_toks)
    return FactorScore(
        round(jaccard, 4),
        weight,
        f"Matching appearance details: {', '.join(shared)}",
    )


def score(report: MissingReport, person: FoundPerson) -> MatchScore:
    """Compute a deterministic weighted match score (0-1) with factor explanations."""
    sex_factor, excluded = _score_sex(report, person)
    name_factor = _score_name(report, person)
    age_factor = _score_age(report, person)
    origin_factor = _score_origin(report, person)
    appearance_factor = _score_appearance(report, person)

    factors = {
        "name": name_factor,
        "age": age_factor,
        "sex": sex_factor,
        "origin": origin_factor,
        "appearance": appearance_factor,
    }
    if excluded:
        return MatchScore(total=0.0, excluded=True, factors=factors)

    total = sum(f.score * f.weight for f in factors.values())
    return MatchScore(total=round(min(1.0, max(0.0, total)), 4), excluded=False, factors=factors)


async def run_match_for_case(session: AsyncSession, case_id: uuid.UUID) -> list[MatchCandidate]:
    """Score every in_care found person against one case and store the top 5 candidates."""
    settings = get_settings()
    report = await session.get(MissingReport, case_id, with_for_update=True)
    if report is None:
        return []

    persons = list(
        (
            await session.execute(
                select(FoundPerson).where(FoundPerson.status == FoundStatus.IN_CARE)
            )
        )
        .scalars()
        .all()
    )

    scored: list[tuple[FoundPerson, MatchScore]] = []
    for person in persons:
        result = score(report, person)
        if not result.excluded and result.total >= settings.match_candidate_floor:
            scored.append((person, result))

    scored.sort(key=lambda item: item[1].total, reverse=True)
    top = scored[:5]
    top_ids = {person.id for person, _ in top}

    existing_rows = list(
        (
            await session.execute(
                select(MatchCandidate).where(MatchCandidate.missing_report_id == report.id)
            )
        )
        .scalars()
        .all()
    )
    for existing in existing_rows:
        if existing.found_person_id not in top_ids and existing.status == MatchStatus.PROPOSED:
            existing.status = MatchStatus.SUPERSEDED

    for person, result in top:
        stmt = (
            pg_insert(MatchCandidate)
            .values(
                missing_report_id=report.id,
                found_person_id=person.id,
                score=result.total,
                factors=result.factors_json(),
                status=MatchStatus.PROPOSED,
            )
            .on_conflict_do_update(
                constraint="uq_match_candidates_missing_report_id_found_person_id",
                set_={
                    "score": result.total,
                    "factors": result.factors_json(),
                    "status": MatchStatus.PROPOSED,
                },
            )
        )
        await session.execute(stmt)

    best_score = top[0][1].total if top else 0.0
    if report.status in {
        CaseStatus.SEARCHING,
        CaseStatus.NO_MATCH_WATCHING,
        CaseStatus.CANDIDATE_FOUND,
    }:
        report.status = (
            CaseStatus.CANDIDATE_FOUND
            if best_score >= settings.match_threshold
            else CaseStatus.NO_MATCH_WATCHING
        )

    await record_audit(
        session,
        actor_type=ActorType.SYSTEM,
        actor_id=None,
        action="match_completed",
        entity="case",
        entity_id=report.id,
        details={"candidates": len(top), "best_score": best_score, "status": report.status.value},
    )
    await session.flush()
    await event_bus.publish("match.updated", case_id=report.id, status=report.status.value)
    await event_bus.publish("case.updated", case_id=report.id, status=report.status.value)

    candidates = list(
        (
            await session.execute(
                select(MatchCandidate)
                .where(
                    MatchCandidate.missing_report_id == report.id,
                    MatchCandidate.status != MatchStatus.SUPERSEDED,
                )
                .order_by(MatchCandidate.score.desc())
            )
        )
        .scalars()
        .all()
    )
    if report.status == CaseStatus.CANDIDATE_FOUND and candidates:
        await _maybe_enqueue_verification(session, report.id, candidates[0])
    return candidates


async def _has_active_verification(session: AsyncSession, case_id: uuid.UUID) -> bool:
    pending = (
        await session.execute(
            select(Verification.id)
            .join(MatchCandidate, MatchCandidate.id == Verification.match_candidate_id)
            .where(
                MatchCandidate.missing_report_id == case_id,
                Verification.result == VerificationResult.PENDING,
            )
            .limit(1)
        )
    ).scalar_one_or_none()
    return pending is not None


async def _maybe_enqueue_verification(
    session: AsyncSession, case_id: uuid.UUID, candidate: MatchCandidate
) -> None:
    if candidate.status != MatchStatus.PROPOSED:
        return
    if await _has_active_verification(session, case_id):
        return
    await jobs.enqueue(
        session,
        "verify.start",
        {"candidate_id": str(candidate.id), "trigger": "matcher:candidate_found"},
    )


async def rerun_match_for_found(session: AsyncSession, found_person_id: uuid.UUID) -> int:
    """Re-score one found person against all searching/watching cases and promote matches."""
    settings = get_settings()
    person = await session.get(FoundPerson, found_person_id)
    if person is None or person.status != FoundStatus.IN_CARE:
        return 0

    cases = list(
        (
            await session.execute(
                select(MissingReport).where(
                    MissingReport.status.in_([CaseStatus.SEARCHING, CaseStatus.NO_MATCH_WATCHING])
                )
            )
        )
        .scalars()
        .all()
    )

    promoted = 0
    for report in cases:
        result = score(report, person)
        if result.excluded or result.total < settings.match_candidate_floor:
            continue
        stmt = (
            pg_insert(MatchCandidate)
            .values(
                missing_report_id=report.id,
                found_person_id=person.id,
                score=result.total,
                factors=result.factors_json(),
                status=MatchStatus.PROPOSED,
            )
            .on_conflict_do_update(
                constraint="uq_match_candidates_missing_report_id_found_person_id",
                set_={
                    "score": result.total,
                    "factors": result.factors_json(),
                    "status": MatchStatus.PROPOSED,
                },
            )
        )
        await session.execute(stmt)
        if result.total >= settings.match_threshold:
            report.status = CaseStatus.CANDIDATE_FOUND
            promoted += 1
            cand = (
                await session.execute(
                    select(MatchCandidate).where(
                        MatchCandidate.missing_report_id == report.id,
                        MatchCandidate.found_person_id == person.id,
                    )
                )
            ).scalar_one_or_none()
            if cand is not None:
                await _maybe_enqueue_verification(session, report.id, cand)
        await event_bus.publish("match.updated", case_id=report.id, status=report.status.value)
        await event_bus.publish("case.updated", case_id=report.id, status=report.status.value)

    await session.flush()
    return promoted


@job_handler("match.run")
async def match_run_handler(payload: dict[str, Any], session: AsyncSession) -> None:
    await run_match_for_case(session, uuid.UUID(str(payload["case_id"])))


@job_handler("match.rerun_for_found")
async def match_rerun_for_found_handler(payload: dict[str, Any], session: AsyncSession) -> None:
    await rerun_match_for_found(session, uuid.UUID(str(payload["found_person_id"])))
