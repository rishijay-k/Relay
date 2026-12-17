"""Create pipeline execution history."""

from alembic import op

revision = "0003"
down_revision = "0002"
branch_labels = None
depends_on = None


def upgrade():

    op.execute("CREATE SCHEMA ops")

    op.execute("""
        CREATE TABLE ops.pipeline_runs (
            run_id UUID PRIMARY KEY,
            pipeline_name TEXT NOT NULL,
            status TEXT NOT NULL
                CHECK (
                    status IN (
                        'running',
                        'success',
                        'failed'
                    )
                ),
            started_at TIMESTAMPTZ NOT NULL
                DEFAULT NOW(),
            completed_at TIMESTAMPTZ,
            duration_ms DOUBLE PRECISION
                CHECK (duration_ms >= 0),
            facts_inserted BIGINT NOT NULL
                DEFAULT 0,
            hourly_rows BIGINT NOT NULL
                DEFAULT 0,
            daily_rows BIGINT NOT NULL
                DEFAULT 0,
            performance_rows BIGINT NOT NULL
                DEFAULT 0,
            error_type TEXT
        )
    """)

    op.execute("""
        CREATE INDEX ix_pipeline_runs_started
        ON ops.pipeline_runs(started_at DESC)
    """)


def downgrade():

    op.execute("DROP TABLE ops.pipeline_runs")

    op.execute("DROP SCHEMA ops")
