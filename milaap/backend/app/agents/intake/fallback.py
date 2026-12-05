"""Deterministic rule-based Intake Agent fallback when all LLM providers are unavailable.

Gazetteer source: NDMA Pakistan Monsoon Floods affected districts and tehsils across Sindh,
Balochistan, Punjab and Khyber Pakhtunkhwa (2022-2025 PDMA/NDMA situation reports).
"""

import re
from dataclasses import dataclass

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.agents.intake.tools import has_minimum_search_fields
from app.agents.runtime import AgentContext, RunOutcome
from app.models.agent import AgentRunStatus, AgentStepKind
from app.models.contact import Contact
from app.models.enums import ActorType, Sex
from app.models.message import Message, MessageDirection, MessagePurpose
from app.models.missing_report import CaseStatus, MissingReport
from app.services import jobs, names
from app.services.audit import record_audit
from app.services.event_bus import event_bus
from app.services.messaging import queue_sms

_URDU_DIGITS = str.maketrans("۰۱۲۳۴۵۶۷۸۹٠١٢٣٤٥٦٧٨٩", "01234567890123456789")

_ROMAN_NUMBERS: dict[str, int] = {
    "ek": 1,
    "aik": 1,
    "do": 2,
    "teen": 3,
    "char": 4,
    "chaar": 4,
    "paanch": 5,
    "panch": 5,
    "chhe": 6,
    "chay": 6,
    "saat": 7,
    "aath": 8,
    "ath": 8,
    "nau": 9,
    "no": 9,
    "das": 10,
    "gyarah": 11,
    "barah": 12,
    "terah": 13,
    "chaudah": 14,
    "pandrah": 15,
    "solah": 16,
    "satrah": 17,
    "atharah": 18,
    "unnees": 19,
    "bees": 20,
}

# Districts in flood-affected provinces (Sindh, Balochistan, Punjab, KP).
FLOOD_DISTRICTS: frozenset[str] = frozenset(
    {
        "dadu",
        "qambar shahdadkot",
        "kamber shahdadkot",
        "jacobabad",
        "shikarpur",
        "larkana",
        "sukkur",
        "khairpur",
        "naushahro feroze",
        "sanghar",
        "badin",
        "mirpurkhas",
        "thatta",
        "sujawal",
        "umerkot",
        "jamshoro",
        "matiari",
        "hyderabad",
        "jaffarabad",
        "nasirabad",
        "sohbatpur",
        "jhal magsi",
        "lasbela",
        "kachhi",
        "bolan",
        "sibi",
        "rajanpur",
        "dera ghazi khan",
        "dg khan",
        "muzaffargarh",
        "layyah",
        "taunsa",
        "swat",
        "nowshera",
        "charsadda",
        "dera ismail khan",
        "di khan",
        "tank",
        "kohistan",
        "dir",
        "chitral",
        "buner",
        "shangla",
    }
)

# Town/tehsil -> parent district mapping for common flood-affected towns.
TOWN_TO_DISTRICT: dict[str, str] = {
    "johi": "Dadu",
    "mehar": "Dadu",
    "khairpur nathan shah": "Dadu",
    "kn shah": "Dadu",
    "sehwan": "Jamshoro",
    "kotri": "Jamshoro",
    "jampur": "Rajanpur",
    "fazilpur": "Rajanpur",
    "rojhan": "Rajanpur",
    "mithankot": "Rajanpur",
    "kalam": "Swat",
    "mingora": "Swat",
    "bahrain": "Swat",
    "usta muhammad": "Jaffarabad",
    "dera murad jamali": "Nasirabad",
    "hub": "Lasbela",
    "uthal": "Lasbela",
    "wah": "Dadu",
    "ratodero": "Larkana",
    "dokri": "Larkana",
    "shahdadkot": "Qambar Shahdadkot",
    "qambar": "Qambar Shahdadkot",
    "garhi khairo": "Jacobabad",
    "thul": "Jacobabad",
    "kandhkot": "Kashmore",
    "rohri": "Sukkur",
    "panno aqil": "Sukkur",
    "kot addu": "Muzaffargarh",
    "alipur": "Muzaffargarh",
    "risalpur": "Nowshera",
    "pabbi": "Nowshera",
    "tangi": "Charsadda",
    "shabqadar": "Charsadda",
}

_NAME_STOP_WORDS = frozenset(
    {
        "hai",
        "he",
        "hain",
        "se",
        "sy",
        "ka",
        "ki",
        "ke",
        "ko",
        "ne",
        "pe",
        "par",
        "mein",
        "main",
        "umar",
        "age",
        "saal",
        "sal",
        "baras",
        "laapata",
        "lapata",
        "missing",
        "gum",
        "from",
        "is",
        "was",
        "aged",
        "wearing",
        "peheni",
        "pehni",
        "pehna",
        "rang",
        "اور",
        "ہے",
        "سے",
        "عمر",
        "سال",
        "لاپتہ",
        *_ROMAN_NUMBERS.keys(),
    }
)

_MALE_RE = re.compile(r"\b(?:beta|bacha|larka|ladka|son|boy)\b|بیٹا|لڑکا|بچہ", re.I)
_FEMALE_RE = re.compile(r"\b(?:beti|bachi|larki|ladki|daughter|girl)\b|بیٹی|لڑکی|بچی", re.I)
_AGE_DIGIT_RE = re.compile(
    r"\b(\d{1,2})\s*(?:saal|sal|baras|years?|yrs?|yr)\b|(\d{1,2})\s*سال",
    re.I,
)
_AGE_WORD_RE = re.compile(
    r"\b(" + "|".join(_ROMAN_NUMBERS) + r")\s*(?:saal|sal|baras)\b",
    re.I,
)
_NAME_INTRO_RE = re.compile(
    r"(?:mera\s+beta|meri\s+beti|naam|name\s+is|my\s+son|my\s+daughter|son|daughter|beta|beti|"
    r"میرا\s+بیٹا|میری\s+بیٹی|نام)\s+([A-Za-z\u0600-\u06FF]+(?:\s+[A-Za-z\u0600-\u06FF]+)?)",
    re.I,
)
_CLOTHING_RE = re.compile(
    r"\b((?:neeli|neela|blue|laal|lal|red|safed|white|kali|kala|black|hari|hara|green|"
    r"peeli|peela|yellow|grey|gray|brown|bhura|pink|gulabi)\s+"
    r"(?:shirt|kameez|qameez|shalwar|kurta|frock|suit|jacket|chadar|dupatta|pants?|trousers?|kapde|kapray))\b|"
    r"((?:نیلی|لال|سفید|کالی|ہری|پیلی)\s+(?:قمیض|شلوار|سوٹ|فراک|شرٹ))",
    re.I,
)
_ORIGIN_SE_RE = re.compile(r"\b([A-Za-z]{3,24})\s+(?:se|sy)\b|\bfrom\s+([A-Za-z]{3,24})\b", re.I)

_GENERIC_FOLLOWUPS: dict[str, tuple[str, str]] = {
    "name": (
        "name",
        "Milaap: Barah-e-karam laapata fard ka poora naam aur umar batayein.",
    ),
    "origin": (
        "origin",
        "Milaap: Barah-e-karam batayein woh kis gaon ya zila ke rehne wale hain?",
    ),
    "age": (
        "age",
        "Milaap: Barah-e-karam laapata fard ki taqreeban umar aur jins (beta/beti) batayein.",
    ),
    "appearance": (
        "appearance",
        "Milaap: Barah-e-karam unke kapron ka rang ya koi khas nishani batayein.",
    ),
}


@dataclass(frozen=True, slots=True)
class ExtractedFields:
    name: str | None = None
    age_years: int | None = None
    sex: Sex | None = None
    origin_village: str | None = None
    origin_district: str | None = None
    clothing: str | None = None


def extract_intake_fields(text: str) -> ExtractedFields:
    """Extract structured missing-person fields from Roman Urdu, Urdu script or English text."""
    normalised = text.translate(_URDU_DIGITS)
    lowered = normalised.lower()

    sex: Sex | None = None
    if _FEMALE_RE.search(normalised):
        sex = Sex.FEMALE
    elif _MALE_RE.search(normalised):
        sex = Sex.MALE

    age_years: int | None = None
    age_match = _AGE_DIGIT_RE.search(normalised)
    if age_match:
        raw_age = age_match.group(1) or age_match.group(2)
        if raw_age:
            parsed = int(raw_age)
            if 0 <= parsed <= 100:
                age_years = parsed
    if age_years is None:
        word_match = _AGE_WORD_RE.search(lowered)
        if word_match:
            age_years = _ROMAN_NUMBERS.get(word_match.group(1).lower())

    name: str | None = None
    name_match = _NAME_INTRO_RE.search(normalised)
    if name_match:
        tokens = [
            tok
            for tok in name_match.group(1).split()
            if tok.lower() not in _NAME_STOP_WORDS
            and tok.lower() not in TOWN_TO_DISTRICT
            and tok.lower() not in FLOOD_DISTRICTS
        ]
        if tokens:
            name = " ".join(tokens[:2])

    origin_village: str | None = None
    origin_district: str | None = None
    for town, district in TOWN_TO_DISTRICT.items():
        if re.search(rf"\b{re.escape(town)}\b", lowered):
            origin_village = town.title()
            origin_district = district
            break
    if origin_district is None:
        for district in FLOOD_DISTRICTS:
            if re.search(rf"\b{re.escape(district)}\b", lowered):
                origin_district = district.title()
                break
    if origin_village is None and origin_district is None:
        se_match = _ORIGIN_SE_RE.search(normalised)
        if se_match:
            place = (se_match.group(1) or se_match.group(2) or "").strip()
            if place and place.lower() not in _NAME_STOP_WORDS:
                origin_village = place.title()

    clothing: str | None = None
    cloth_match = _CLOTHING_RE.search(normalised)
    if cloth_match:
        clothing = (cloth_match.group(1) or cloth_match.group(2) or "").strip()

    return ExtractedFields(
        name=name,
        age_years=age_years,
        sex=sex,
        origin_village=origin_village,
        origin_district=origin_district,
        clothing=clothing,
    )


async def run_intake_fallback(ctx: AgentContext, session: AsyncSession) -> RunOutcome:
    """Deterministic fallback when Gemini and Ollama are both unavailable."""
    report = await session.get(MissingReport, ctx.case_id, with_for_update=True)
    assert report is not None
    contact = await session.get(Contact, report.contact_id)
    assert contact is not None

    inbound_texts = (
        (
            await session.execute(
                select(Message.body)
                .where(
                    Message.missing_report_id == report.id,
                    Message.direction == MessageDirection.IN,
                )
                .order_by(Message.created_at)
            )
        )
        .scalars()
        .all()
    )
    combined = " \n ".join(inbound_texts) if inbound_texts else (report.raw_text or "")
    extracted = extract_intake_fields(combined)

    staff_edited = set(report.edited_by_staff or [])
    updated_fields: list[str] = []
    for field_name in (
        "name",
        "age_years",
        "sex",
        "origin_village",
        "origin_district",
        "clothing",
    ):
        value = getattr(extracted, field_name)
        if value is None or field_name in staff_edited:
            continue
        if getattr(report, field_name) in (None, "", Sex.UNKNOWN):
            setattr(report, field_name, value)
            updated_fields.append(field_name)
            if field_name == "name" and isinstance(value, str):
                report.name_variants = names.name_variants(value)

    if updated_fields:
        report.extraction_confidence = 0.35

    await ctx.recorder.record(
        AgentStepKind.FALLBACK,
        "fallback_extract",
        {"reason": "model_unavailable", "updated_fields": updated_fields},
        session=session,
    )

    ready, missing = has_minimum_search_fields(report)
    if ready:
        report.status = CaseStatus.SEARCHING
        await jobs.enqueue(session, "match.run", {"case_id": str(report.id)})
        await record_audit(
            session,
            actor_type=ActorType.AGENT,
            actor_id=None,
            action="case_ready_for_search",
            entity="case",
            entity_id=report.id,
            details={"mode": "fallback", "run_id": str(ctx.run_id)},
        )
        await ctx.recorder.record(
            AgentStepKind.FALLBACK,
            "fallback_ready",
            {"status": report.status.value},
            session=session,
        )
    elif report.followups_asked < ctx.settings.intake_max_followups and not contact.opted_out:
        if not report.name and not (report.age_years is not None and report.sex != Sex.UNKNOWN):
            key, text = _GENERIC_FOLLOWUPS["name"]
        elif not report.origin_village and not report.origin_district:
            key, text = _GENERIC_FOLLOWUPS["origin"]
        elif report.age_years is None:
            key, text = _GENERIC_FOLLOWUPS["age"]
        else:
            key, text = _GENERIC_FOLLOWUPS["appearance"]
        msg = await queue_sms(session, contact, report, text, MessagePurpose.FOLLOWUP)
        report.followups_asked += 1
        report.status = CaseStatus.NEEDS_INFO
        await ctx.recorder.record(
            AgentStepKind.FALLBACK,
            "fallback_followup",
            {"question_key": key, "message_id": str(msg.id)},
            session=session,
        )
        await event_bus.publish("message.created", case_id=report.id, message_id=msg.id)
    else:
        report.status = CaseStatus.ESCALATED
        await record_audit(
            session,
            actor_type=ActorType.AGENT,
            actor_id=None,
            action="case_escalated",
            entity="case",
            entity_id=report.id,
            details={"mode": "fallback", "missing": missing, "run_id": str(ctx.run_id)},
        )
        await ctx.recorder.record(
            AgentStepKind.FALLBACK,
            "fallback_escalate",
            {"missing": missing},
            session=session,
        )

    await session.flush()
    await event_bus.publish("case.updated", case_id=report.id, status=report.status.value)
    return RunOutcome(run_id=ctx.run_id, status=AgentRunStatus.FALLBACK, actions_taken=1)
