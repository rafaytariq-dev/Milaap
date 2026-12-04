"""Create committed rows for tests. Each call uses its own session on the test database."""

import itertools
from functools import lru_cache

from app.core.security import create_access_token, hash_password
from app.db.session import get_sessionmaker
from app.models.camp import Camp
from app.models.enums import Role
from app.models.user import User

DEFAULT_PASSWORD = "correct-horse-battery-staple"

_sequence = itertools.count(1)


@lru_cache(maxsize=8)
def _password_hash(password: str) -> str:
    # argon2 is deliberately slow; hash each distinct test password once per run.
    return hash_password(password)


async def make_camp(
    name: str | None = None, *, district: str = "Dadu", address_text: str | None = None
) -> Camp:
    camp = Camp(
        name=name or f"Test camp {next(_sequence)}", district=district, address_text=address_text
    )
    async with get_sessionmaker()() as session:
        session.add(camp)
        await session.commit()
    return camp


async def make_user(
    role: Role | str,
    camp: Camp | None = None,
    *,
    email: str | None = None,
    full_name: str | None = None,
    password: str = DEFAULT_PASSWORD,
    is_active: bool = True,
) -> User:
    role = Role(role)
    number = next(_sequence)
    user = User(
        email=(email or f"{role.value}{number}@milaap.test").lower(),
        full_name=full_name or f"Test {role.value.title()} {number}",
        role=role,
        camp_id=camp.id if camp else None,
        is_active=is_active,
        password_hash=_password_hash(password),
    )
    async with get_sessionmaker()() as session:
        session.add(user)
        await session.commit()
    return user


def auth_headers(user: User) -> dict[str, str]:
    return {"Authorization": f"Bearer {create_access_token(user.id, user.role)}"}
