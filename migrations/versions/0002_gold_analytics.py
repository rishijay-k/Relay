"""Create Relay Gold analytical tables."""

from alembic import op

revision = "0002"
down_revision = "0001"
branch_labels = None
depends_on = None


def upgrade():

    op.execute("""
        CREATE TABLE gold.hourly_usage (
            bucket_start TIMESTAMPTZ NOT NULL,
            provider_id BIGINT NOT NULL
                REFERENCES silver.dim_provider(provider_id),
            model_id BIGINT NOT NULL,
            is_simulated BOOLEAN NOT NULL,
            request_count BIGINT NOT NULL
                CHECK (request_count >= 0),
            prompt_tokens BIGINT NOT NULL
                CHECK (prompt_tokens >= 0),
            completion_tokens BIGINT NOT NULL
                CHECK (completion_tokens >= 0),
            total_tokens BIGINT GENERATED ALWAYS AS (
                prompt_tokens + completion_tokens
            ) STORED,
            fallback_count BIGINT NOT NULL
                CHECK (
                    fallback_count >= 0
                    AND fallback_count <= request_count
                ),
            refreshed_at TIMESTAMPTZ NOT NULL
                DEFAULT NOW(),
            PRIMARY KEY (
                bucket_start,
                provider_id,
                model_id,
                is_simulated
            ),
            FOREIGN KEY (model_id, provider_id)
                REFERENCES silver.dim_model(
                    model_id, provider_id
                )
        )
    """)

    op.execute("""
        CREATE TABLE gold.daily_usage (
            usage_date DATE NOT NULL,
            is_simulated BOOLEAN NOT NULL,
            request_count BIGINT NOT NULL
                CHECK (request_count >= 0),
            prompt_tokens BIGINT NOT NULL
                CHECK (prompt_tokens >= 0),
            completion_tokens BIGINT NOT NULL
                CHECK (completion_tokens >= 0),
            total_tokens BIGINT GENERATED ALWAYS AS (
                prompt_tokens + completion_tokens
            ) STORED,
            refreshed_at TIMESTAMPTZ NOT NULL
                DEFAULT NOW(),
            PRIMARY KEY (
                usage_date,
                is_simulated
            )
        )
    """)

    op.execute("""
        CREATE TABLE gold.provider_performance (
            usage_date DATE NOT NULL,
            provider_id BIGINT NOT NULL
                REFERENCES silver.dim_provider(provider_id),
            is_simulated BOOLEAN NOT NULL,
            request_count BIGINT NOT NULL
                CHECK (request_count > 0),
            avg_latency_ms DOUBLE PRECISION NOT NULL,
            p50_latency_ms DOUBLE PRECISION NOT NULL,
            p95_latency_ms DOUBLE PRECISION NOT NULL,
            p99_latency_ms DOUBLE PRECISION NOT NULL,
            max_latency_ms DOUBLE PRECISION NOT NULL,
            fallback_count BIGINT NOT NULL
                CHECK (
                    fallback_count >= 0
                    AND fallback_count <= request_count
                ),
            refreshed_at TIMESTAMPTZ NOT NULL
                DEFAULT NOW(),
            CHECK (
                p50_latency_ms >= 0
                AND p50_latency_ms <= p95_latency_ms
                AND p95_latency_ms <= p99_latency_ms
                AND p99_latency_ms <= max_latency_ms
            ),
            PRIMARY KEY (
                usage_date,
                provider_id,
                is_simulated
            )
        )
    """)


def downgrade():

    op.execute(
        "DROP TABLE gold.provider_performance"
    )

    op.execute(
        "DROP TABLE gold.daily_usage"
    )

    op.execute(
        "DROP TABLE gold.hourly_usage"
    )
