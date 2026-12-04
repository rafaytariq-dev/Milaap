"""Enums shared by more than one feature.

The PostgreSQL types are created by migration ``0002_kernel``. Models reference them through
the ``*_TYPE`` objects below, which never try to create the type themselves.
Enums used by a single feature live in that feature's model with a domain prefix
(``found_``, ``case_``, ``message_``, ``job_``).
"""

import enum

from sqlalchemy.dialects.postgresql import ENUM


class Role(enum.StrEnum):
    ADMIN = "admin"
    COORDINATOR = "coordinator"
    VOLUNTEER = "volunteer"


class Sex(enum.StrEnum):
    MALE = "male"
    FEMALE = "female"
    UNKNOWN = "unknown"


class ActorType(enum.StrEnum):
    USER = "user"
    AGENT = "agent"
    SYSTEM = "system"
    GATEWAY = "gateway"


def _values(enum_class: type[enum.Enum]) -> list[str]:
    return [str(member.value) for member in enum_class]


ROLE_TYPE = ENUM(Role, name="user_role", create_type=False, values_callable=_values)
SEX_TYPE = ENUM(Sex, name="person_sex", create_type=False, values_callable=_values)
ACTOR_TYPE_TYPE = ENUM(
    ActorType, name="audit_actor_type", create_type=False, values_callable=_values
)
