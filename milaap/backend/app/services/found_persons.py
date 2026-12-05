"""The found-person registry: registration, search, edits, status and private facts.

Visibility: admins and coordinators see every camp; a volunteer sees only their own camp, and
records elsewhere answer 404 as if they did not exist. Role checks for status changes and
fact deletion happen in the routes.

Private-fact answers are encrypted the moment they arrive and are never returned, logged or
written to the audit log.
"""

import uuid
from datetime import UTC, datetime, timedelta

from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import get_settings
from app.core.errors import AppError
from app.core.security import encrypt_text, keyed_hash
from app.models.enums import ActorType, Role
from app.models.found_person import FoundPerson, FoundStatus
from app.models.private_fact import PrivateFact
from app.repositories import camps as camps_repo
from app.repositories import found_persons as repo
from app.schemas.auth import CurrentUser
from app.schemas.common import Page, PageParams
from app.schemas.registry import (
    FactDeleted,
    FactIn,
    FactOut,
    FoundPersonCreate,
    FoundPersonFilters,
    FoundPersonOut,
    FoundPersonSummary,
    FoundPersonUpdate,
    StatusChange,
)
from app.services import jobs, names
from app.services.audit import record_audit

FACT_TOPICS: tuple[str, ...] = (
    "Mother's name",
    "Father's name",
    "A sibling's name",
    "Home village or mohalla",
    "A grandparent's name",
    "A family nickname",
)

ADULT_AGE = 18

ALLOWED_TRANSITIONS: dict[FoundStatus, frozenset[FoundStatus]] = {
    FoundStatus.IN_CARE: frozenset({FoundStatus.REUNITED, FoundStatus.TRANSFERRED}),
}

_ENTITY = "found_person"


def _not_found() -> AppError:
    return AppError("not_found", "Found person not found.", 404)


def _facts_required() -> AppError:
    message = "A child must have at least one private fact."
    return AppError(
        "facts_required_for_minor", message, 422, [{"field": "facts", "message": message}]
    )


def _is_volunteer(actor: CurrentUser) -> bool:
    return actor.role is Role.VOLUNTEER


def _check_visible(actor: CurrentUser, person: FoundPerson) -> None:
    if _is_volunteer(actor) and person.camp_id != actor.camp_id:
        raise _not_found()


def derive_is_minor(approx_age: int | None, stated_minor: bool) -> bool:
    """Under 18 when the age is known; otherwise what the volunteer stated."""
    return approx_age < ADULT_AGE if approx_age is not None else stated_minor


def answer_key(answer: str) -> str:
    """Keyed hash of the normalised answer, for comparing replies without decrypting."""
    return keyed_hash(names.normalize(answer))


def _new_fact(person_id: uuid.UUID, actor: CurrentUser, fact: FactIn) -> PrivateFact:
    return PrivateFact(
        found_person_id=person_id,
        topic=fact.topic,
        answer_enc=encrypt_text(fact.answer),
        answer_key=answer_key(fact.answer),
        created_by=actor.id,
    )


def _summary(person: FoundPerson, camp_name: str) -> FoundPersonSummary:
    return FoundPersonSummary(
        id=person.id,
        ref_no=person.ref_no,
        name=person.name,
        approx_age=person.approx_age,
        age_is_estimate=person.age_is_estimate,
        sex=person.sex,
        is_minor=person.is_minor,
        status=person.status,
        camp_id=person.camp_id,
        camp_name=camp_name,
        created_at=person.created_at,
    )


def _detail(
    person: FoundPerson, camp_name: str, registered_by_name: str, facts: list[PrivateFact]
) -> FoundPersonOut:
    return FoundPersonOut(
        **_summary(person, camp_name).model_dump(),
        stated_village=person.stated_village,
        stated_district=person.stated_district,
        clothing=person.clothing,
        marks=person.marks,
        notes=person.notes,
        expires_at=person.expires_at,
        updated_at=person.updated_at,
        registered_by=person.registered_by,
        registered_by_name=registered_by_name,
        facts=[FactOut.model_validate(fact) for fact in facts],
    )


async def _load_visible(
    session: AsyncSession, actor: CurrentUser, person_id: uuid.UUID
) -> tuple[FoundPerson, str, str]:
    found = await repo.get_with_names(session, person_id)
    if found is None:
        raise _not_found()
    _check_visible(actor, found[0])
    return found


async def _audit(
    session: AsyncSession,
    actor: CurrentUser,
    action: str,
    person_id: uuid.UUID,
    details: dict[str, object],
) -> None:
    await record_audit(
        session,
        actor_type=ActorType.USER,
        actor_id=actor.id,
        action=action,
        entity=_ENTITY,
        entity_id=person_id,
        details=details,
    )


def _search_filters(actor: CurrentUser, filters: FoundPersonFilters) -> repo.SearchFilters:
    q = filters.q
    groups = tuple(tuple(group) for group in names.token_variant_groups(q)) if q else ()
    return repo.SearchFilters(
        # A volunteer always searches their own camp, whatever they ask for.
        camp_id=actor.camp_id if _is_volunteer(actor) else filters.camp_id,
        status=filters.status,
        is_minor=filters.is_minor,
        min_age=filters.min_age,
        max_age=filters.max_age,
        ref_no=q.upper() if q else None,
        text=q,
        token_variant_groups=groups,
    )


async def list_found_persons(
    session: AsyncSession, actor: CurrentUser, filters: FoundPersonFilters, params: PageParams
) -> Page[FoundPersonSummary]:
    rows, total = await repo.search(
        session, _search_filters(actor, filters), offset=params.offset, limit=params.limit
    )
    return Page(
        data=[_summary(person, camp_name) for person, camp_name in rows],
        meta=params.meta(total),
    )


async def create_found_person(
    session: AsyncSession, actor: CurrentUser, data: FoundPersonCreate
) -> FoundPersonOut:
    if _is_volunteer(actor):
        camp_id = actor.camp_id
        if camp_id is None:
            raise AppError("forbidden", "Your account is not assigned to a camp.", 403)
    elif data.camp_id is None:
        message = "Choose the camp where this person is."
        raise AppError("camp_required", message, 422, [{"field": "camp_id", "message": message}])
    else:
        camp_id = data.camp_id
    camp = await camps_repo.get(session, camp_id)
    if camp is None:
        message = "This camp does not exist."
        raise AppError("camp_not_found", message, 422, [{"field": "camp_id", "message": message}])

    is_minor = derive_is_minor(data.approx_age, data.is_minor)
    if is_minor and not data.facts:
        raise _facts_required()

    person = FoundPerson(
        camp_id=camp.id,
        registered_by=actor.id,
        name=data.name,
        name_variants=names.name_variants(data.name),
        approx_age=data.approx_age,
        age_is_estimate=data.age_is_estimate,
        sex=data.sex,
        stated_village=data.stated_village,
        stated_district=data.stated_district,
        clothing=data.clothing,
        marks=data.marks,
        notes=data.notes,
        is_minor=is_minor,
        status=FoundStatus.IN_CARE,
    )
    session.add(person)
    await session.flush()
    facts = [_new_fact(person.id, actor, fact) for fact in data.facts]
    session.add_all(facts)
    await _audit(
        session,
        actor,
        "found_person_created",
        person.id,
        {"ref_no": person.ref_no, "camp_id": str(camp.id), "facts": len(facts)},
    )
    await jobs.enqueue(session, "match.rerun_for_found", {"found_person_id": str(person.id)})
    await session.commit()
    return _detail(person, camp.name, actor.full_name, facts)


async def get_found_person(
    session: AsyncSession, actor: CurrentUser, person_id: uuid.UUID
) -> FoundPersonOut:
    person, camp_name, registered_by_name = await _load_visible(session, actor, person_id)
    facts = await repo.list_facts(session, person.id)
    return _detail(person, camp_name, registered_by_name, facts)


async def update_found_person(
    session: AsyncSession, actor: CurrentUser, person_id: uuid.UUID, data: FoundPersonUpdate
) -> FoundPersonOut:
    person, camp_name, registered_by_name = await _load_visible(session, actor, person_id)
    changes = data.model_dump(exclude_unset=True)
    stated_minor = changes.pop("is_minor", person.is_minor)
    approx_age = changes.get("approx_age", person.approx_age)
    changes["is_minor"] = derive_is_minor(approx_age, stated_minor)
    if "name" in changes:
        changes["name_variants"] = names.name_variants(changes["name"])

    changed = [field for field, value in changes.items() if getattr(person, field) != value]
    facts = await repo.list_facts(session, person.id)
    if changes["is_minor"] and not facts:
        raise _facts_required()
    if not changed:
        return _detail(person, camp_name, registered_by_name, facts)

    for field in changed:
        setattr(person, field, changes[field])
    await _audit(
        session,
        actor,
        "found_person_updated",
        person.id,
        # Field names only: values may be personal details.
        {"fields": sorted(field for field in changed if field != "name_variants")},
    )
    match_fields = {
        "name",
        "approx_age",
        "sex",
        "stated_village",
        "stated_district",
        "clothing",
        "marks",
    }
    if match_fields & set(changed):
        await jobs.enqueue(session, "match.rerun_for_found", {"found_person_id": str(person.id)})
    await session.flush()
    await session.commit()
    return _detail(person, camp_name, registered_by_name, facts)


async def change_status(
    session: AsyncSession, actor: CurrentUser, person_id: uuid.UUID, data: StatusChange
) -> FoundPersonOut:
    person, camp_name, registered_by_name = await _load_visible(session, actor, person_id)
    if data.status not in ALLOWED_TRANSITIONS.get(person.status, frozenset()):
        raise AppError(
            "invalid_status_transition",
            f"A record that is {person.status.value.replace('_', ' ')} cannot become "
            f"{data.status.value.replace('_', ' ')}.",
            409,
        )
    previous = person.status
    person.status = data.status
    person.expires_at = datetime.now(UTC) + timedelta(days=get_settings().record_retention_days)
    await _audit(
        session,
        actor,
        "found_person_status_changed",
        person.id,
        {"from": previous.value, "to": data.status.value, "note": data.note},
    )
    await session.flush()
    await session.commit()
    facts = await repo.list_facts(session, person.id)
    return _detail(person, camp_name, registered_by_name, facts)


async def add_fact(
    session: AsyncSession, actor: CurrentUser, person_id: uuid.UUID, data: FactIn
) -> FactOut:
    person, _camp_name, _registered_by = await _load_visible(session, actor, person_id)
    fact = _new_fact(person.id, actor, data)
    session.add(fact)
    await session.flush()
    await _audit(
        session,
        actor,
        "private_fact_added",
        person.id,
        {"fact_id": str(fact.id), "topic": fact.topic},
    )
    await session.commit()
    return FactOut.model_validate(fact)


async def delete_fact(
    session: AsyncSession, actor: CurrentUser, person_id: uuid.UUID, fact_id: uuid.UUID
) -> FactDeleted:
    person, _camp_name, _registered_by = await _load_visible(session, actor, person_id)
    fact = await repo.get_fact(session, person.id, fact_id)
    if fact is None:
        raise AppError("not_found", "Private fact not found.", 404)
    if person.is_minor and await repo.count_facts(session, person.id) <= 1:
        raise AppError(
            "facts_required_for_minor",
            "This is the child's only private fact. Add another before deleting it.",
            409,
        )
    await session.delete(fact)
    await _audit(
        session,
        actor,
        "private_fact_deleted",
        person.id,
        {"fact_id": str(fact.id), "topic": fact.topic},
    )
    await session.commit()
    return FactDeleted(id=fact_id)
