"""Create a staff account from the command line.

    python -m scripts.create_user --email admin@example.org --name "Camp Admin" --role admin

The password is asked for with ``getpass`` (typed twice). When standard input is not a
terminal (for example in automated setup), the first line of standard input is used instead.
It is never accepted as an argument, so it cannot end up in shell history or process lists.

``--update`` changes an existing account with that email (name, role, camp, password) and
re-activates it, instead of refusing.
"""

import argparse
import asyncio
import getpass
import sys
import uuid

from pydantic import TypeAdapter, ValidationError
from sqlalchemy import select

from app.core.security import hash_password
from app.db.session import dispose_engine, get_sessionmaker
from app.models.camp import Camp
from app.models.enums import ActorType, Role
from app.models.user import User
from app.schemas.common import Email
from app.services.audit import record_audit

MIN_PASSWORD_LENGTH = 12


class CommandError(Exception):
    pass


def _parse_args(argv: list[str] | None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Create a Milaap staff account.")
    parser.add_argument("--email", required=True)
    parser.add_argument("--name", required=True, help="Full name shown in the app.")
    parser.add_argument("--role", required=True, choices=[role.value for role in Role])
    parser.add_argument("--camp-id", type=uuid.UUID, help="Required for volunteers.")
    parser.add_argument(
        "--update", action="store_true", help="Update the account if the email already exists."
    )
    return parser.parse_args(argv)


def _read_password() -> str:
    if not sys.stdin.isatty():
        password = sys.stdin.readline().rstrip("\r\n")
    else:
        password = getpass.getpass("Password: ")
        if getpass.getpass("Repeat password: ") != password:
            raise CommandError("The passwords do not match.")
    if len(password) < MIN_PASSWORD_LENGTH:
        raise CommandError(f"The password must be at least {MIN_PASSWORD_LENGTH} characters.")
    return password


async def create_user(
    *,
    email: str,
    full_name: str,
    role: Role,
    camp_id: uuid.UUID | None,
    password: str,
    update: bool,
) -> tuple[User, bool]:
    """Create (or with ``update``, change) the account. Returns the user and whether it is new."""
    if role is Role.VOLUNTEER and camp_id is None:
        raise CommandError("Volunteers must belong to a camp: pass --camp-id.")
    async with get_sessionmaker()() as session:
        if camp_id is not None and await session.get(Camp, camp_id) is None:
            raise CommandError(f"No camp has id {camp_id}.")
        user = await session.scalar(select(User).where(User.email == email))
        created = user is None
        if user is None:
            user = User(email=email)
            session.add(user)
        elif not update:
            raise CommandError(f"An account with email {email} already exists (use --update).")
        user.full_name = full_name
        user.role = role
        user.camp_id = camp_id
        user.is_active = True
        user.password_hash = hash_password(password)
        await session.flush()
        await record_audit(
            session,
            actor_type=ActorType.SYSTEM,
            actor_id=None,
            action="user_created" if created else "user_updated",
            entity="user",
            entity_id=user.id,
            details={"role": role.value, "source": "cli"},
        )
        await session.commit()
        return user, created


async def _main(argv: list[str] | None) -> int:
    args = _parse_args(argv)
    try:
        email = TypeAdapter(Email).validate_python(args.email)
    except ValidationError:
        print("Error: enter a valid email address.", file=sys.stderr)
        return 2
    try:
        password = _read_password()
        user, created = await create_user(
            email=email,
            full_name=args.name.strip(),
            role=Role(args.role),
            camp_id=args.camp_id,
            password=password,
            update=args.update,
        )
    except CommandError as exc:
        print(f"Error: {exc}", file=sys.stderr)
        return 1
    finally:
        await dispose_engine()
    print(f"{'Created' if created else 'Updated'} {user.role.value} {user.email} (id {user.id}).")
    return 0


def main(argv: list[str] | None = None) -> int:
    return asyncio.run(_main(argv))


if __name__ == "__main__":
    raise SystemExit(main())
