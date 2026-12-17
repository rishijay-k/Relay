from dataclasses import dataclass
from typing import Literal
from uuid import UUID

Role = Literal["admin", "developer", "viewer"]


@dataclass(frozen=True)
class AuthenticatedIdentity:
    key_id: UUID
    organization_id: UUID
    organization_name: str
    role: Role
    rate_limit_capacity: int
    rate_limit_refill: float
    daily_token_budget: int


class AuthenticationError(RuntimeError):
    pass


class AuthorizationError(RuntimeError):
    pass


def require_role(
    identity: AuthenticatedIdentity,
    allowed_roles: set[Role],
) -> None:

    if identity.role not in allowed_roles:
        raise AuthorizationError(
            "Insufficient permissions"
        )
