from enum import Enum


class Role(str, Enum):
    ADMIN = "admin"
    MANAGER = "manager"
    AGENT = "agent"
    USER = "user"


DEFAULT_ROLE = Role.USER


# Roles allowed to see every ticket in the system.
FULL_VISIBILITY_ROLES = frozenset({Role.ADMIN, Role.MANAGER})


def is_valid_role(value: str) -> bool:
    return value in {role.value for role in Role}
