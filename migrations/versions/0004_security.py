"""Create Relay security and organization schemas."""

from alembic import op

revision = "0004"
down_revision = "0003"
branch_labels = None
depends_on = None


def upgrade():

    op.execute("CREATE SCHEMA security")

    op.execute("""
        CREATE TABLE security.organizations (
            organization_id UUID PRIMARY KEY,
            name TEXT NOT NULL UNIQUE,
            is_active BOOLEAN NOT NULL DEFAULT TRUE,
            created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
        )
    """)

    op.execute("""
        CREATE TABLE security.api_keys (
            key_id UUID PRIMARY KEY,
            organization_id UUID NOT NULL
                REFERENCES security.organizations(
                    organization_id
                ),
            key_name TEXT NOT NULL,
            key_prefix TEXT NOT NULL UNIQUE,
            key_hash TEXT NOT NULL UNIQUE,
            role TEXT NOT NULL
                CHECK (
                    role IN (
                        'admin',
                        'developer',
                        'viewer'
                    )
                ),
            is_active BOOLEAN NOT NULL DEFAULT TRUE,
            created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
            expires_at TIMESTAMPTZ,
            revoked_at TIMESTAMPTZ,
            CHECK (
                expires_at IS NULL
                OR expires_at > created_at
            )
        )
    """)

    op.execute("""
        CREATE TABLE security.organization_policies (
            organization_id UUID PRIMARY KEY
                REFERENCES security.organizations(
                    organization_id
                ),
            rate_limit_capacity INTEGER NOT NULL
                DEFAULT 10
                CHECK (rate_limit_capacity > 0),
            rate_limit_refill DOUBLE PRECISION NOT NULL
                DEFAULT 2.0
                CHECK (
                    rate_limit_refill > 0
                    AND rate_limit_refill < 'Infinity'::float8
                ),
            daily_token_budget BIGINT NOT NULL
                DEFAULT 100000
                CHECK (daily_token_budget > 0),
            updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
        )
    """)

    op.execute("""
        CREATE INDEX ix_api_keys_organization
        ON security.api_keys(organization_id)
    """)

    op.execute("""
        ALTER TABLE bronze.request_events
        ADD COLUMN organization_id UUID
            REFERENCES security.organizations(
                organization_id
            )
    """)

    op.execute("""
        CREATE INDEX ix_requests_organization_time
        ON bronze.request_events(
            organization_id, event_time
        )
    """)


def downgrade():

    op.execute("""
        ALTER TABLE bronze.request_events
        DROP COLUMN organization_id
    """)

    op.execute(
        "DROP TABLE security.organization_policies"
    )

    op.execute("DROP TABLE security.api_keys")

    op.execute("DROP TABLE security.organizations")

    op.execute("DROP SCHEMA security")
