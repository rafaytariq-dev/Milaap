"""Idempotently create synthetic messaging cases for demonstrations."""

import asyncio
import os

from sqlalchemy import select

from app.core.security import hash_password
from app.db.session import get_sessionmaker
from app.models.enums import Role, Sex
from app.models.missing_report import MissingReport
from app.models.user import User
from app.schemas.auth import CurrentUser
from app.schemas.intake import CaseCreate
from app.services.cases import create_case

EMAIL = "demo-cases@milaap.test"


async def seed() -> None:
    password = os.environ.get("SEED_PASSWORD", "")
    async with get_sessionmaker()() as session:
        existing = await session.scalar(
            select(MissingReport).where(MissingReport.raw_text.like("Synthetic seed case%"))
        )
        if existing is not None:
            print("Case seed already present; no changes made.")
            return
        user = await session.scalar(select(User).where(User.email == EMAIL))
        if user is None:
            if len(password) < 12:
                raise SystemExit("SEED_PASSWORD (at least 12 characters) is required.")
            user = User(
                email=EMAIL,
                full_name="Synthetic Case Coordinator",
                role=Role.COORDINATOR,
                password_hash=hash_password(password),
                is_active=True,
            )
            session.add(user)
            await session.commit()
        actor = CurrentUser.model_validate(user)
        names = ["Ali", "Ayesha", "Hussain", "Fatima", "Zainab", "Bilal"]
        for index in range(12):
            await create_case(
                session,
                actor,
                CaseCreate(
                    phone=f"0300{1000000 + index:07d}",
                    name=names[index % len(names)],
                    age_years=7 + index,
                    sex=Sex.UNKNOWN,
                    origin_village="Synthetic Village",
                    origin_district="Dadu",
                    last_seen_place="Synthetic relief point",
                    clothing="Clearly synthetic demo clothing",
                    notes=f"Synthetic seed case {index + 1}",
                ),
            )
        print("Created 12 synthetic cases and queued their acknowledgements.")


if __name__ == "__main__":
    asyncio.run(seed())
