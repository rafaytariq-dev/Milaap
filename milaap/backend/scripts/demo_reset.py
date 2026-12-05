"""Wipe and reseed the database for live demo rehearsals.

Refuses to run unless `--confirm-reset <database host>` matches the configured host, and
refuses on the Neon `main` branch unless `--allow-main` is also given.
"""

import argparse
import asyncio
import os
import sys
from datetime import UTC, datetime, timedelta
from pathlib import Path

from sqlalchemy import text
from sqlalchemy.engine import make_url

BACKEND_DIR = Path(__file__).resolve().parent.parent
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))


async def _reset_and_seed(password: str) -> None:
    from app.core.security import encrypt_text, hash_password, keyed_hash
    from app.db.session import dispose_engine, get_sessionmaker
    from app.models.agent import MatchCandidate, MatchStatus
    from app.models.camp import Camp
    from app.models.contact import Contact
    from app.models.enums import Role, Sex
    from app.models.found_person import FoundPerson, FoundStatus
    from app.models.message import (
        Message,
        MessageChannel,
        MessageDirection,
        MessagePurpose,
        MessageStatus,
    )
    from app.models.missing_report import CaseSource, CaseStatus, MissingReport
    from app.models.private_fact import PrivateFact
    from app.models.user import User
    from app.models.verification import Verification, VerificationResult
    from app.services import names

    pw_hash = hash_password(password)
    now = datetime.now(UTC)

    async with get_sessionmaker()() as session, session.begin():
        await session.execute(
            text(
                "TRUNCATE TABLE agent_steps, agent_runs, approvals, reunifications, "
                "verifications, match_candidates, private_facts, found_persons, messages, "
                "missing_reports, contacts, audit_logs, jobs, users, camps "
                "RESTART IDENTITY CASCADE"
            )
        )

        camps = [
            Camp(name="Dadu Relief Camp", district="Dadu", address_text="Degree College Ground, Dadu"),
            Camp(name="Jamshoro Shelter", district="Jamshoro", address_text="University Road, Jamshoro"),
            Camp(name="Sukkur Base Camp", district="Sukkur", address_text="Barrage Colony, Sukkur"),
        ]
        session.add_all(camps)
        await session.flush()

        users = [
            User(
                email="admin@milaap.pk",
                full_name="Ayesha Admin",
                role=Role.ADMIN,
                password_hash=pw_hash,
            ),
            User(
                email="coordinator1@milaap.pk",
                full_name="Kamran Coordinator",
                role=Role.COORDINATOR,
                password_hash=pw_hash,
            ),
            User(
                email="coordinator2@milaap.pk",
                full_name="Sadia Coordinator",
                role=Role.COORDINATOR,
                password_hash=pw_hash,
            ),
            User(
                email="volunteer.dadu@milaap.pk",
                full_name="Bilal Dadu Volunteer",
                role=Role.VOLUNTEER,
                camp_id=camps[0].id,
                password_hash=pw_hash,
            ),
            User(
                email="volunteer.jamshoro@milaap.pk",
                full_name="Zain Jamshoro Volunteer",
                role=Role.VOLUNTEER,
                camp_id=camps[1].id,
                password_hash=pw_hash,
            ),
            User(
                email="volunteer.sukkur@milaap.pk",
                full_name="Hina Sukkur Volunteer",
                role=Role.VOLUNTEER,
                camp_id=camps[2].id,
                password_hash=pw_hash,
            ),
        ]
        session.add_all(users)
        await session.flush()
        vol_dadu = users[3]

        # Demo child: Ali, about 9, Johi, blue shirt, scar on left hand, Dadu camp
        demo_ali = FoundPerson(
            camp_id=camps[0].id,
            registered_by=vol_dadu.id,
            name="Ali",
            name_variants=names.name_variants("Ali"),
            approx_age=9,
            age_is_estimate=True,
            sex=Sex.MALE,
            stated_village="Johi",
            stated_district="Dadu",
            clothing="blue shirt",
            marks="scar on left hand",
            is_minor=True,
        )
        session.add(demo_ali)
        await session.flush()
        session.add(
            PrivateFact(
                found_person_id=demo_ali.id,
                topic="Younger sister's name",
                answer_enc=encrypt_text("Sana"),
                answer_key=keyed_hash(names.normalize("Sana")),
                created_by=vol_dadu.id,
            )
        )

        # 29 additional synthetic found persons (total 30)
        sample_names = [
            ("Fatima", Sex.FEMALE, 7, "Sehwan", "Jamshoro", "green kameez", "Amna"),
            ("Usman", Sex.MALE, 11, "Mehar", "Dadu", "white shalwar", "Tariq"),
            ("Zainab", Sex.FEMALE, 4, "Kotri", "Jamshoro", "red frock", "Razia"),
            ("Hassan", Sex.MALE, 6, "Rohri", "Sukkur", "grey kurta", "Nadia"),
            ("Amina", Sex.FEMALE, 8, "Pano Aqil", "Sukkur", "yellow dupatta", "Farah"),
        ]
        extra_persons: list[FoundPerson] = []
        for idx in range(29):
            nm, sx, age, vil, dist, cloth, fact_ans = sample_names[idx % len(sample_names)]
            full_name = f"{nm} {idx + 1}" if idx >= len(sample_names) else nm
            camp = camps[idx % len(camps)]
            fp = FoundPerson(
                camp_id=camp.id,
                registered_by=vol_dadu.id,
                name=full_name,
                name_variants=names.name_variants(full_name),
                approx_age=age,
                age_is_estimate=True,
                sex=sx,
                stated_village=vil,
                stated_district=dist,
                clothing=cloth,
                is_minor=age < 18,
            )
            session.add(fp)
            extra_persons.append(fp)
        await session.flush()

        for idx, fp in enumerate(extra_persons):
            fact_ans = sample_names[idx % len(sample_names)][6]
            session.add(
                PrivateFact(
                    found_person_id=fp.id,
                    topic="Mother's name",
                    answer_enc=encrypt_text(fact_ans),
                    answer_key=keyed_hash(names.normalize(fact_ans)),
                    created_by=vol_dadu.id,
                )
            )

        # 8 historic cases in varied states
        historic_specs = [
            ("03001110001", "Sara", 7, Sex.FEMALE, "Sehwan", "Jamshoro", CaseStatus.REUNITED, -1),
            ("03001110002", "Bilal", 10, Sex.MALE, "Kotri", "Jamshoro", CaseStatus.ESCALATED, 0),
            ("03001110003", "Noor", 5, Sex.FEMALE, "Rohri", "Sukkur", CaseStatus.NO_MATCH_WATCHING, 0),
            ("03001110004", "Hamza", 12, Sex.MALE, "Mehar", "Dadu", CaseStatus.NO_MATCH_WATCHING, 0),
            ("03001110005", "Fatima", 7, Sex.FEMALE, "Sehwan", "Jamshoro", CaseStatus.AWAITING_APPROVAL, 0),
            ("03001110006", "Ayesha", 6, Sex.FEMALE, "Sukkur", "Sukkur", CaseStatus.SEARCHING, 0),
            ("03001110007", "Omar", 8, Sex.MALE, "Dadu", "Dadu", CaseStatus.RECEIVED, 0),
            ("03001110008", "Hira", 9, Sex.FEMALE, "Jamshoro", "Jamshoro", CaseStatus.NEEDS_INFO, 0),
        ]
        for phone, nm, age, sx, vil, dist, st, day_offset in historic_specs:
            e164 = f"+92{phone[1:]}"
            contact = Contact(
                phone_hash=keyed_hash(e164),
                phone_enc=encrypt_text(e164),
                phone_last4=e164[-4:],
                last_seen_at=now + timedelta(days=day_offset),
            )
            session.add(contact)
            await session.flush()
            rep = MissingReport(
                contact_id=contact.id,
                source=CaseSource.SMS,
                status=st,
                name=nm,
                name_variants=names.name_variants(nm),
                age_years=age,
                sex=sx,
                origin_village=vil,
                origin_district=dist,
                raw_text=f"Looking for {nm} age {age} from {vil}",
            )
            session.add(rep)
            await session.flush()
            if st == CaseStatus.REUNITED:
                rep.updated_at = now + timedelta(days=-1)
            if st == CaseStatus.AWAITING_APPROVAL:
                cand = MatchCandidate(
                    missing_report_id=rep.id,
                    found_person_id=extra_persons[0].id,
                    score=0.91,
                    factors={"name": {"score": 1.0, "weight": 0.35, "reason": "Name matches"}},
                    status=MatchStatus.VERIFIED,
                )
                session.add(cand)
                await session.flush()
                q_msg = Message(
                    direction=MessageDirection.OUT,
                    contact_id=contact.id,
                    missing_report_id=rep.id,
                    body="Walida ka naam kya hai?",
                    purpose=MessagePurpose.VERIFICATION,
                    status=MessageStatus.SENT,
                    channel=MessageChannel.TEST,
                )
                session.add(q_msg)
                await session.flush()
                pf = extra_persons[0]
                pf_row = (
                    await session.execute(
                        text("SELECT id FROM private_facts WHERE found_person_id = :fid LIMIT 1"),
                        {"fid": pf.id},
                    )
                ).first()
                if pf_row is not None:
                    session.add(
                        Verification(
                            match_candidate_id=cand.id,
                            private_fact_id=pf_row[0],
                            question_text="Walida ka naam kya hai?",
                            question_message_id=q_msg.id,
                            claimed_value="Amna",
                            result=VerificationResult.MATCH,
                            graded_at=now,
                            expires_at=now + timedelta(hours=24),
                        )
                    )

    await dispose_engine()
    print("Demo reset complete. Seeded logins (emails only):")
    for u in users:
        print(f"  - {u.email} ({u.role.value})")


def main() -> None:
    parser = argparse.ArgumentParser(description="Reset and seed Milaap demo database.")
    parser.add_argument("--confirm-reset", required=True, help="Configured database host")
    parser.add_argument(
        "--allow-main", action="store_true", help="Required if running on Neon main branch"
    )
    args = parser.parse_args()

    from app.core.config import get_settings

    settings = get_settings()
    db_url = settings.database_url.get_secret_value()
    host = make_url(db_url).host or ""
    if args.confirm_reset != host:
        raise SystemExit(
            f"Refused: --confirm-reset '{args.confirm_reset}' does not match configured host '{host}'."
        )
    if "main" in db_url.lower() and not args.allow_main:
        raise SystemExit("Refused: pass --allow-main to reset a main branch database.")

    password = os.environ.get("SEED_PASSWORD", "").strip()
    if not password:
        raise SystemExit("SEED_PASSWORD environment variable must be set.")

    asyncio.run(_reset_and_seed(password))


if __name__ == "__main__":
    main()
