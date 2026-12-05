# ruff: noqa: RUF001
"""Tests for deterministic matcher, API endpoints, health?deep=true and migration 0006."""

import uuid

import pytest
from httpx import AsyncClient
from sqlalchemy import select

from app.db.session import get_sessionmaker
from app.models.agent import MatchCandidate, MatchStatus
from app.models.enums import Role, Sex
from app.models.found_person import FoundPerson, FoundStatus
from app.models.missing_report import CaseSource, CaseStatus, MissingReport
from app.models.private_fact import PrivateFact
from app.schemas.auth import CurrentUser
from app.schemas.registry import FactIn, FoundPersonCreate
from app.services import names
from app.services.found_persons import create_found_person
from app.services.matcher import run_match_for_case, score
from app.services.messaging import get_or_create_contact
from app.worker.runner import run_once
from tests.conftest import run_alembic
from tests.factories import auth_headers, make_camp, make_user


def _report(**kwargs: object) -> MissingReport:
    defaults: dict[str, object] = {
        "id": uuid.uuid4(),
        "contact_id": uuid.uuid4(),
        "source": CaseSource.SMS,
        "status": CaseStatus.SEARCHING,
        "name": "Ali",
        "name_variants": names.name_variants("Ali"),
        "age_years": 9,
        "sex": Sex.MALE,
        "origin_village": "Johi",
        "origin_district": "Dadu",
        "clothing": "neeli shirt",
        "marks": None,
    }
    defaults.update(kwargs)
    return MissingReport(**defaults)  # type: ignore[arg-type]


def _person(**kwargs: object) -> FoundPerson:
    defaults: dict[str, object] = {
        "id": uuid.uuid4(),
        "camp_id": uuid.uuid4(),
        "registered_by": uuid.uuid4(),
        "name": "Ali",
        "name_variants": names.name_variants("Ali"),
        "approx_age": 9,
        "age_is_estimate": True,
        "sex": Sex.MALE,
        "stated_village": "Johi",
        "stated_district": "Dadu",
        "clothing": "blue shirt",
        "marks": None,
        "is_minor": True,
        "status": FoundStatus.IN_CARE,
    }
    defaults.update(kwargs)
    return FoundPerson(**defaults)  # type: ignore[arg-type]


def test_matcher_factor_scoring_and_sex_exclusion() -> None:
    # Exact match including Roman/Urdu colour folding ("neeli shirt" == "blue shirt")
    exact = score(_report(), _person())
    assert not exact.excluded
    assert exact.total == 1.0

    # Urdu name variant ("علی" matches "Ali")
    urdu = score(_report(name="علی", name_variants=names.name_variants("علی")), _person())
    assert urdu.factors["name"].score == 1.0

    # Age bands
    assert score(_report(age_years=10), _person(approx_age=9)).factors["age"].score == 1.0
    assert score(_report(age_years=12), _person(approx_age=9)).factors["age"].score == 0.6
    assert score(_report(age_years=14), _person(approx_age=9)).factors["age"].score == 0.3
    assert score(_report(age_years=18), _person(approx_age=9)).factors["age"].score == 0.0

    # Sex exclusion
    excluded = score(_report(sex=Sex.FEMALE), _person(sex=Sex.MALE))
    assert excluded.excluded
    assert excluded.total == 0.0

    # Village vs district
    same_dist = score(
        _report(origin_village="Mehar", origin_district="Dadu"),
        _person(stated_village="Johi", stated_district="Dadu"),
    )
    assert same_dist.factors["origin"].score == 0.6


async def test_demo_child_ranking_and_superseding() -> None:
    camp = await make_camp("Dadu Relief Camp", district="Dadu")
    user = await make_user(Role.COORDINATOR, camp=camp)
    actor = CurrentUser(
        id=user.id, email=user.email, full_name=user.full_name, role=user.role, camp_id=camp.id
    )
    async with get_sessionmaker()() as session:
        demo_ali = await create_found_person(
            session,
            actor,
            FoundPersonCreate(
                camp_id=camp.id,
                name="Ali",
                approx_age=9,
                sex=Sex.MALE,
                stated_village="Johi",
                stated_district="Dadu",
                clothing="blue shirt",
                is_minor=True,
                facts=[FactIn(topic="Mother's name", answer="Saima")],
            ),
        )
        other = await create_found_person(
            session,
            actor,
            FoundPersonCreate(
                camp_id=camp.id,
                name="Bilal",
                approx_age=14,
                sex=Sex.MALE,
                stated_village="Swat",
                stated_district="Swat",
                clothing="red jacket",
                is_minor=True,
                facts=[FactIn(topic="Mother's name", answer="Nadia")],
            ),
        )

    async with get_sessionmaker()() as session, session.begin():
        contact = await get_or_create_contact(session, "03001234567")
        report = MissingReport(
            contact_id=contact.id,
            source=CaseSource.SMS,
            status=CaseStatus.SEARCHING,
            name="Ali",
            name_variants=names.name_variants("Ali"),
            age_years=9,
            sex=Sex.MALE,
            origin_village="Johi",
            origin_district="Dadu",
            clothing="neeli shirt",
        )
        session.add(report)
        await session.flush()
        case_id = report.id

    async with get_sessionmaker()() as session, session.begin():
        cands = await run_match_for_case(session, case_id)
        assert len(cands) >= 1
        assert cands[0].found_person_id == demo_ali.id
        assert float(cands[0].score) >= 0.70

    async with get_sessionmaker()() as session:
        refreshed = await session.get(MissingReport, case_id)
        assert refreshed is not None
        assert refreshed.status == CaseStatus.CANDIDATE_FOUND

    # Change report to match Bilal instead -> Ali becomes superseded
    async with get_sessionmaker()() as session, session.begin():
        report = await session.get(MissingReport, case_id)
        assert report is not None
        report.name = "Bilal"
        report.name_variants = names.name_variants("Bilal")
        report.age_years = 14
        report.origin_village = "Swat"
        report.origin_district = "Swat"
        report.clothing = "red jacket"
        await run_match_for_case(session, case_id)

    async with get_sessionmaker()() as session:
        ali_row = await session.scalar(
            select(MatchCandidate).where(
                MatchCandidate.missing_report_id == case_id,
                MatchCandidate.found_person_id == demo_ali.id,
            )
        )
        bilal_row = await session.scalar(
            select(MatchCandidate).where(
                MatchCandidate.missing_report_id == case_id,
                MatchCandidate.found_person_id == other.id,
            )
        )
        assert bilal_row is not None
        assert bilal_row.status == MatchStatus.PROPOSED
        assert ali_row is not None
        assert ali_row.status == MatchStatus.SUPERSEDED


async def test_registering_found_person_promotes_watching_case() -> None:
    camp = await make_camp("Dadu Camp", district="Dadu")
    user = await make_user(Role.COORDINATOR, camp=camp)
    actor = CurrentUser(
        id=user.id, email=user.email, full_name=user.full_name, role=user.role, camp_id=camp.id
    )

    async with get_sessionmaker()() as session, session.begin():
        contact = await get_or_create_contact(session, "03009876543")
        report = MissingReport(
            contact_id=contact.id,
            source=CaseSource.SMS,
            status=CaseStatus.NO_MATCH_WATCHING,
            name="Zainab",
            name_variants=names.name_variants("Zainab"),
            age_years=6,
            sex=Sex.FEMALE,
            origin_village="Mehar",
            origin_district="Dadu",
            clothing="laal frock",
        )
        session.add(report)
        await session.flush()
        case_id = report.id

    async with get_sessionmaker()() as session:
        await create_found_person(
            session,
            actor,
            FoundPersonCreate(
                camp_id=camp.id,
                name="Zainab",
                approx_age=6,
                sex=Sex.FEMALE,
                stated_village="Mehar",
                stated_district="Dadu",
                clothing="red frock",
                is_minor=True,
                facts=[FactIn(topic="Father's name", answer="SECRET-FATHER-XYZ")],
            ),
        )

    assert await run_once()
    async with get_sessionmaker()() as session:
        report = await session.get(MissingReport, case_id)
        assert report is not None
        assert report.status == CaseStatus.CANDIDATE_FOUND


async def test_api_runs_candidates_rerun_and_health_deep(client: AsyncClient) -> None:
    camp = await make_camp("Dadu Camp", district="Dadu")
    admin = await make_user(Role.ADMIN)
    coord = await make_user(Role.COORDINATOR)
    vol = await make_user(Role.VOLUNTEER, camp=camp)

    actor = CurrentUser(
        id=coord.id, email=coord.email, full_name=coord.full_name, role=coord.role, camp_id=None
    )
    async with get_sessionmaker()() as session:
        fp = await create_found_person(
            session,
            actor,
            FoundPersonCreate(
                camp_id=camp.id,
                name="Ali",
                approx_age=9,
                sex=Sex.MALE,
                stated_village="Johi",
                stated_district="Dadu",
                clothing="blue shirt",
                is_minor=True,
                facts=[FactIn(topic="Mother's name", answer="TOP-SECRET-MOTHER-NAME")],
            ),
        )

    async with get_sessionmaker()() as session, session.begin():
        contact = await get_or_create_contact(session, "03005551234")
        report = MissingReport(
            contact_id=contact.id,
            source=CaseSource.SMS,
            status=CaseStatus.SEARCHING,
            name="Ali",
            name_variants=names.name_variants("Ali"),
            age_years=9,
            sex=Sex.MALE,
            origin_village="Johi",
            origin_district="Dadu",
            clothing="neeli shirt",
        )
        session.add(report)
        await session.flush()
        case_id = report.id
        await run_match_for_case(session, case_id)

    # Candidates never leak private-fact answers
    res = await client.get(f"/api/v1/cases/{case_id}/candidates", headers=auth_headers(vol))
    assert res.status_code == 200
    assert "TOP-SECRET-MOTHER-NAME" not in res.text
    assert res.json()["data"][0]["found_person"]["id"] == str(fp.id)

    # Runs list
    runs_res = await client.get(f"/api/v1/cases/{case_id}/runs", headers=auth_headers(vol))
    assert runs_res.status_code == 200

    # Rerun role checks: volunteer forbidden, coordinator allowed
    assert (
        await client.post(f"/api/v1/cases/{case_id}/rerun-intake", headers=auth_headers(vol))
    ).status_code == 403
    assert (
        await client.post(f"/api/v1/cases/{case_id}/rerun-match", headers=auth_headers(vol))
    ).status_code == 403
    assert (
        await client.post(f"/api/v1/cases/{case_id}/rerun-intake", headers=auth_headers(coord))
    ).status_code == 202
    assert (
        await client.post(f"/api/v1/cases/{case_id}/rerun-match", headers=auth_headers(coord))
    ).status_code == 202

    # Health ?deep=true is admin-only
    assert (await client.get("/api/v1/health?deep=true")).status_code == 401
    assert (
        await client.get("/api/v1/health?deep=true", headers=auth_headers(coord))
    ).status_code == 403
    deep_res = await client.get("/api/v1/health?deep=true", headers=auth_headers(admin))
    assert deep_res.status_code == 200
    assert "reachable" in deep_res.json()["data"]["llm"]


def test_migration_0006_downgrade_and_upgrade_roundtrip() -> None:
    heads = run_alembic("heads")
    assert heads.returncode == 0
    assert len([line for line in heads.stdout.splitlines() if line.strip()]) == 1
    assert run_alembic("downgrade", "0005_merge").returncode == 0
    assert run_alembic("upgrade", "head").returncode == 0
