"""Load clearly synthetic demo data for the registry: camps, staff and 30 found people.

    SEED_PASSWORD='a long demo password' python -m scripts.seed_registry

Idempotent: camps and accounts are matched by name and email, people by the ``SEED-NN``
marker in their notes, so running it again creates nothing twice. Every seeded account gets
the password from ``SEED_PASSWORD`` (at least 12 characters; the script refuses to run
without it). Passwords are never printed.

Everyone here is fictional. The demo child for the end-to-end story is SEED-01: Ali, about 9,
from Johi, blue shirt, scar on the left hand, at Dadu relief camp, with the private fact
"Younger sister's name".
"""

import asyncio
import os
from dataclasses import dataclass

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.security import hash_password
from app.db.session import dispose_engine, get_sessionmaker
from app.models.camp import Camp
from app.models.enums import ActorType, Role, Sex
from app.models.found_person import FoundPerson, FoundStatus
from app.models.user import User
from app.schemas.auth import CurrentUser
from app.schemas.registry import FactIn, FoundPersonCreate, StatusChange
from app.services import found_persons as registry
from app.services.audit import record_audit

MIN_PASSWORD_LENGTH = 12
MARKER = "Synthetic demo record"

CAMPS: tuple[tuple[str, str, str], ...] = (
    ("Dadu relief camp", "Dadu", "Government Boys High School, Dadu (demo address)"),
    ("Johi relief camp", "Dadu", "Tent village beside the Johi canal bridge (demo address)"),
    ("Mehar relief camp", "Dadu", "Mehar bypass grounds (demo address)"),
)

# (email, full name, role, camp name or None)
USERS: tuple[tuple[str, str, Role, str | None], ...] = (
    ("admin@seed.milaap.test", "Demo Admin", Role.ADMIN, None),
    ("coordinator@seed.milaap.test", "Demo Coordinator", Role.COORDINATOR, None),
    (
        "volunteer.dadu@seed.milaap.test",
        "Demo Volunteer (Dadu)",
        Role.VOLUNTEER,
        "Dadu relief camp",
    ),
    (
        "volunteer.johi@seed.milaap.test",
        "Demo Volunteer (Johi)",
        Role.VOLUNTEER,
        "Johi relief camp",
    ),
    (
        "volunteer.mehar@seed.milaap.test",
        "Demo Volunteer (Mehar)",
        Role.VOLUNTEER,
        "Mehar relief camp",
    ),
)


@dataclass(frozen=True)
class SeedPerson:
    camp: str
    name: str | None
    age: int | None
    sex: Sex
    village: str | None
    clothing: str | None
    marks: str | None
    facts: tuple[tuple[str, str], ...]
    status: FoundStatus = FoundStatus.IN_CARE
    is_minor: bool = False
    extra_notes: str = ""


DADU, JOHI, MEHAR = (camp[0] for camp in CAMPS)
M, F, U = Sex.MALE, Sex.FEMALE, Sex.UNKNOWN

PEOPLE: tuple[SeedPerson, ...] = (
    SeedPerson(
        DADU,
        "Ali",
        9,
        M,
        "Johi",
        "Blue shirt",
        "Scar on left hand",
        (("Younger sister's name", "Sana"),),
    ),
    SeedPerson(
        DADU,
        "Muhammad Ali",
        34,
        M,
        "Khairpur Nathan Shah",
        "White shalwar kameez",
        None,
        (("Mother's name", "Rashida"),),
    ),
    SeedPerson(
        DADU,
        "Fatima",
        7,
        F,
        "Mehar",
        "Red frock",
        "Pierced ears",
        (("Father's name", "Ghulam Rasool"), ("A sibling's name", "Bilal")),
    ),
    SeedPerson(DADU, "زینب", 12, F, "Johi", "Green dupatta", None, (("Mother's name", "Shazia"),)),
    SeedPerson(
        DADU,
        None,
        3,
        M,
        None,
        "Yellow vest",
        "Birthmark on right cheek",
        (("A family nickname", "Munna"),),
        extra_notes="Too young to say his name.",
    ),
    SeedPerson(
        DADU,
        "Hussain",
        15,
        M,
        "Dadu",
        "Grey school uniform",
        None,
        (("Home village or mohalla", "Mohalla Qasimabad"),),
    ),
    SeedPerson(
        DADU,
        "Ayesha Bibi",
        62,
        F,
        "Phulji",
        "Black chador",
        "Walks with a stick",
        (("A grandparent's name", "Allah Bachayo"),),
    ),
    SeedPerson(
        DADU,
        "Mohd Usman",
        41,
        M,
        "Johi",
        "Brown waistcoat",
        "Missing left little finger",
        (("Father's name", "Abdul Karim"),),
        status=FoundStatus.REUNITED,
    ),
    SeedPerson(DADU, "Sana", 5, F, "Johi", "Pink shalwar", None, (("Mother's name", "Nasreen"),)),
    SeedPerson(
        DADU,
        "Zenab",
        27,
        F,
        "Bhan Saeedabad",
        "Blue dupatta",
        None,
        (("A sibling's name", "Kulsoom"),),
    ),
    SeedPerson(
        JOHI,
        "Hussein",
        8,
        M,
        "Wahi Pandhi",
        "Striped T-shirt",
        "Burn mark on left arm",
        (("Father's name", "Nazir Ahmed"),),
    ),
    SeedPerson(
        JOHI, "محمد", 11, M, "Johi", "Orange shirt", None, (("A family nickname", "Pappu"),)
    ),
    SeedPerson(
        JOHI,
        "Aisha",
        16,
        F,
        "Chhinni",
        "Purple kameez",
        None,
        (("Mother's name", "Parveen"), ("Home village or mohalla", "Chhinni bazaar")),
    ),
    SeedPerson(
        JOHI,
        "Ghulam Mustafa",
        55,
        M,
        "Johi",
        "White turban",
        "Grey beard",
        (("A sibling's name", "Ghulam Murtaza"),),
        status=FoundStatus.TRANSFERRED,
    ),
    SeedPerson(
        JOHI,
        None,
        None,
        U,
        None,
        "Small green blanket",
        None,
        (("A family nickname", "Guddu"),),
        is_minor=True,
        extra_notes="Infant; age not known.",
    ),
    SeedPerson(
        JOHI,
        "Rukhsana",
        33,
        F,
        "Drigh Bala",
        "Maroon shawl",
        None,
        (("Father's name", "Haji Wali Muhammad"),),
    ),
    SeedPerson(
        JOHI,
        "Imran",
        13,
        M,
        "Johi",
        "Cricket jersey",
        "Chipped front tooth",
        (("A sibling's name", "Kamran"),),
    ),
    SeedPerson(JOHI, "فاطمہ", 10, F, "Mehar", "Yellow frock", None, (("Mother's name", "Saima"),)),
    SeedPerson(
        JOHI,
        "Bashir Ahmed",
        70,
        M,
        "Pat Gul Muhammad",
        "Blue shalwar kameez",
        "Hearing aid in right ear",
        (("A grandparent's name", "Pir Bux"),),
    ),
    SeedPerson(
        JOHI,
        "Nadia",
        22,
        F,
        "Johi",
        "Olive green kameez",
        None,
        (("Home village or mohalla", "Mohalla Soomra"),),
    ),
    SeedPerson(
        MEHAR,
        "Ali Raza",
        6,
        M,
        "Mehar",
        "Red cap",
        "Mole above right eyebrow",
        (("Father's name", "Raza Muhammad"),),
    ),
    SeedPerson(
        MEHAR,
        "Hussain Bux",
        48,
        M,
        "Faridabad",
        "Khaki shirt",
        None,
        (("Mother's name", "Mai Jindo"),),
    ),
    SeedPerson(
        MEHAR,
        "عائشہ",
        4,
        F,
        "Mehar",
        "White frock with flowers",
        None,
        (("A family nickname", "Gudiya"),),
    ),
    SeedPerson(
        MEHAR, "Fatma", 39, F, "Radhan", "Black abaya", None, (("A sibling's name", "Zubaida"),)
    ),
    SeedPerson(
        MEHAR,
        "Zainab",
        14,
        F,
        "Mehar",
        "Blue school uniform",
        "Glasses",
        (("Father's name", "Akbar Ali"), ("A grandparent's name", "Noor Jahan")),
    ),
    SeedPerson(
        MEHAR,
        None,
        2,
        F,
        None,
        "Pink romper",
        "Small scar on chin",
        (("A family nickname", "Chanda"),),
        extra_notes="Cannot say her name yet.",
    ),
    SeedPerson(
        MEHAR,
        "Mohammad Iqbal",
        29,
        M,
        "Mehar",
        "Denim jacket",
        "Tattoo on right wrist",
        (("Home village or mohalla", "Ward 4, Mehar"),),
        status=FoundStatus.REUNITED,
    ),
    SeedPerson(
        MEHAR, "Shabana", 45, F, "Kakar", "Brown chador", None, (("Mother's name", "Hajran"),)
    ),
    SeedPerson(
        MEHAR,
        "Husain",
        17,
        M,
        "Mehar",
        "Football shirt",
        "Plaster on right arm",
        (("A sibling's name", "Sakina"),),
    ),
    SeedPerson(
        MEHAR, "Aly", 10, M, "Johi", "Green shirt", None, (("Father's name", "Sher Muhammad"),)
    ),
)


def _marker(number: int) -> str:
    return f"{MARKER} SEED-{number:02d}. Not a real person."


def _read_password() -> str:
    password = os.environ.get("SEED_PASSWORD", "")
    if len(password) < MIN_PASSWORD_LENGTH:
        raise SystemExit(
            f"Set SEED_PASSWORD (at least {MIN_PASSWORD_LENGTH} characters) to seed demo data. "
            "Every seeded account gets this password."
        )
    return password


async def _seed_camps(session: AsyncSession) -> tuple[dict[str, Camp], int]:
    camps: dict[str, Camp] = {}
    created = 0
    for name, district, address in CAMPS:
        camp = await session.scalar(select(Camp).where(Camp.name == name))
        if camp is None:
            camp = Camp(name=name, district=district, address_text=address)
            session.add(camp)
            await session.flush()
            await record_audit(
                session,
                actor_type=ActorType.SYSTEM,
                actor_id=None,
                action="camp_created",
                entity="camp",
                entity_id=camp.id,
                details={"name": name, "source": "seed"},
            )
            created += 1
        camps[name] = camp
    await session.commit()
    return camps, created


async def _seed_users(
    session: AsyncSession, camps: dict[str, Camp], password: str
) -> tuple[dict[str, User], int]:
    users: dict[str, User] = {}
    created = 0
    password_hash: str | None = None
    for email, full_name, role, camp_name in USERS:
        user = await session.scalar(select(User).where(User.email == email))
        if user is None:
            password_hash = password_hash or hash_password(password)
            user = User(
                email=email,
                full_name=full_name,
                role=role,
                camp_id=camps[camp_name].id if camp_name else None,
                is_active=True,
                password_hash=password_hash,
            )
            session.add(user)
            await session.flush()
            await record_audit(
                session,
                actor_type=ActorType.SYSTEM,
                actor_id=None,
                action="user_created",
                entity="user",
                entity_id=user.id,
                details={"role": role.value, "source": "seed"},
            )
            created += 1
        users[email] = user
    await session.commit()
    return users, created


def _actor(user: User) -> CurrentUser:
    return CurrentUser.model_validate(user)


async def _seed_people(
    session: AsyncSession, camps: dict[str, Camp], users: dict[str, User]
) -> tuple[int, int]:
    existing = set(
        (
            await session.scalars(
                select(FoundPerson.notes).where(FoundPerson.notes.like(f"{MARKER} SEED-%"))
            )
        ).all()
    )
    coordinator = _actor(users["coordinator@seed.milaap.test"])
    volunteers = {
        camp_name: _actor(users[email])
        for email, _name, role, camp_name in USERS
        if role is Role.VOLUNTEER and camp_name
    }
    created = 0
    for number, person in enumerate(PEOPLE, start=1):
        marker = _marker(number)
        notes = f"{marker} {person.extra_notes}".strip()
        if any(note and note.startswith(marker) for note in existing):
            continue
        record = await registry.create_found_person(
            session,
            volunteers[person.camp],
            FoundPersonCreate(
                camp_id=camps[person.camp].id,
                name=person.name,
                approx_age=person.age,
                age_is_estimate=True,
                sex=person.sex,
                is_minor=person.is_minor,
                stated_village=person.village,
                stated_district="Dadu" if person.village else None,
                clothing=person.clothing,
                marks=person.marks,
                notes=notes,
                facts=[FactIn(topic=topic, answer=answer) for topic, answer in person.facts],
            ),
        )
        if person.status is not FoundStatus.IN_CARE:
            await registry.change_status(
                session,
                coordinator,
                record.id,
                StatusChange(status=person.status, note="Demo data: status set by the seed."),
            )
        created += 1
    return created, len(PEOPLE) - created


async def seed(password: str) -> None:
    async with get_sessionmaker()() as session:
        camps, camps_created = await _seed_camps(session)
        users, users_created = await _seed_users(session, camps, password)
        people_created, people_existing = await _seed_people(session, camps, users)
    print(f"Camps:  {camps_created} created, {len(CAMPS) - camps_created} already present")
    print(f"Users:  {users_created} created, {len(USERS) - users_created} already present")
    for email, _name, role, camp_name in USERS:
        print(f"        {role.value:<11} {email}" + (f" ({camp_name})" if camp_name else ""))
    print(f"People: {people_created} created, {people_existing} already present")
    print("Demo child: SEED-01, Ali, about 9, at Dadu relief camp.")
    print("Seeded accounts use the password from SEED_PASSWORD.")


async def _main() -> None:
    password = _read_password()
    try:
        await seed(password)
    finally:
        await dispose_engine()


if __name__ == "__main__":
    asyncio.run(_main())
