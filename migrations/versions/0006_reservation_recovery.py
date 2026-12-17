from alembic import op

revision = "0006"
down_revision = "0005"
branch_labels = None
depends_on = None


def upgrade():

    op.execute("""
        CREATE TABLE security.reservation_recoveries (
            reservation_id UUID PRIMARY KEY
                REFERENCES security.token_reservations(
                    reservation_id
                ),
            actual_tokens BIGINT NOT NULL
                CHECK (actual_tokens >= 0),
            operator_name TEXT NOT NULL,
            evidence_reference TEXT NOT NULL,
            recovered_at TIMESTAMPTZ NOT NULL
                DEFAULT NOW()
        )
    """)


def downgrade():

    op.execute("""
        DROP TABLE security.reservation_recoveries
    """)
