from uuid import uuid4

import pytest

from security.identity import (
    AuthenticatedIdentity,
    AuthorizationError,
    require_role,
)


def make_identity(role):

    return AuthenticatedIdentity(
        key_id=uuid4(),
        organization_id=uuid4(),
        organization_name="test-organization",
        role=role,
        rate_limit_capacity=10,
        rate_limit_refill=2.0,
        daily_token_budget=100000,
    )


@pytest.mark.parametrize(
    "role",
    ["admin", "developer"],
)
def test_inference_permission(role):

    require_role(
        make_identity(role),
        {"admin", "developer"},
    )


def test_viewer_cannot_execute_inference():

    with pytest.raises(AuthorizationError):

        require_role(
            make_identity("viewer"),
            {"admin", "developer"},
        )


def test_admin_can_manage_policies():

    require_role(
        make_identity("admin"),
        {"admin"},
    )


@pytest.mark.parametrize(
    "role",
    ["developer", "viewer"],
)
def test_non_admin_cannot_manage_policies(role):

    with pytest.raises(AuthorizationError):

        require_role(
            make_identity(role),
            {"admin"},
        )


@pytest.mark.parametrize(
    "role",
    ["admin", "developer", "viewer"],
)
def test_analytics_permission(role):

    require_role(
        make_identity(role),
        {"admin", "developer", "viewer"},
    )
