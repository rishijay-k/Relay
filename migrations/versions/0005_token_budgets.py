"""Create atomic daily token budget ledger."""

from alembic import op

revision = "0005"
down_revision = "0004"
branch_labels = None
depends_on = None


def upgrade():

    op.execute("""
        CREATE TABLE security.daily_token_usage (
            organization_id UUID NOT NULL
                REFERENCES security.organizations(
                    organization_id
                ),
            usage_date DATE NOT NULL,
            reserved_tokens BIGINT NOT NULL DEFAULT 0
                CHECK (reserved_tokens >= 0),
            consumed_tokens BIGINT NOT NULL DEFAULT 0
                CHECK (consumed_tokens >= 0),
            updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
            PRIMARY KEY (organization_id, usage_date)
        )
    """)

    op.execute("""
        CREATE TABLE security.token_reservations (
            reservation_id UUID PRIMARY KEY,
            organization_id UUID NOT NULL,
            usage_date DATE NOT NULL,
            reserved_tokens BIGINT NOT NULL
                CHECK (reserved_tokens > 0),
            actual_tokens BIGINT
                CHECK (actual_tokens >= 0),
            created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
            settled_at TIMESTAMPTZ,
            FOREIGN KEY (organization_id, usage_date)
                REFERENCES security.daily_token_usage(
                    organization_id, usage_date
                ),
            CHECK (
                (actual_tokens IS NULL AND settled_at IS NULL)
                OR
                (actual_tokens IS NOT NULL
                 AND settled_at IS NOT NULL)
            )
        )
    """)

    op.execute("""
        CREATE INDEX ix_token_reservations_pending
        ON security.token_reservations(
            organization_id, usage_date
        )
        WHERE settled_at IS NULL
    """)


def downgrade():

    op.execute(
        "DROP TABLE security.token_reservations"
    )

    op.execute(
        "DROP TABLE security.daily_token_usage"
    )
