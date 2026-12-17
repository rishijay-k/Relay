"""Initialize Relay analytical data architecture."""

from alembic import op

revision = "0001"
down_revision = None
branch_labels = None
depends_on = None


def upgrade():
    op.execute("CREATE SCHEMA bronze")
    op.execute("CREATE SCHEMA silver")
    op.execute("CREATE SCHEMA gold")

    op.execute("""
        CREATE TABLE bronze.request_events (
            request_id UUID PRIMARY KEY,
            requested_model TEXT NOT NULL,
            served_model TEXT,
            provider TEXT,
            status_code INTEGER NOT NULL
                CHECK (status_code BETWEEN 100 AND 599),
            prompt_tokens BIGINT NOT NULL DEFAULT 0
                CHECK (prompt_tokens >= 0),
            completion_tokens BIGINT NOT NULL DEFAULT 0
                CHECK (completion_tokens >= 0),
            total_tokens BIGINT GENERATED ALWAYS AS (
                prompt_tokens + completion_tokens
            ) STORED,
            latency_ms DOUBLE PRECISION NOT NULL
                CHECK (latency_ms >= 0
                    AND latency_ms < 'Infinity'::float8),
            fallback_used BOOLEAN NOT NULL DEFAULT FALSE,
            is_simulated BOOLEAN NOT NULL,
            event_time TIMESTAMPTZ NOT NULL DEFAULT NOW(),
            ingested_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
        )
    """)

    op.execute("""
        CREATE TABLE bronze.provider_attempts (
            attempt_id UUID PRIMARY KEY,
            request_id UUID NOT NULL
                REFERENCES bronze.request_events(request_id),
            provider TEXT NOT NULL,
            attempt_number INTEGER NOT NULL
                CHECK (attempt_number > 0),
            status TEXT NOT NULL
                CHECK (status IN (
                    'success', 'failed', 'skipped'
                )),
            latency_ms DOUBLE PRECISION NOT NULL
                CHECK (latency_ms >= 0
                    AND latency_ms < 'Infinity'::float8),
            error_type TEXT,
            event_time TIMESTAMPTZ NOT NULL DEFAULT NOW(),
            UNIQUE (request_id, attempt_number)
        )
    """)

    op.execute("""
        CREATE TABLE silver.dim_provider (
            provider_id BIGINT GENERATED ALWAYS
                AS IDENTITY PRIMARY KEY,
            provider_name TEXT NOT NULL UNIQUE,
            provider_type TEXT NOT NULL
                CHECK (provider_type IN (
                    'local', 'cloud', 'simulated'
                )),
            created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
        )
    """)

    op.execute("""
        CREATE TABLE silver.dim_model (
            model_id BIGINT GENERATED ALWAYS
                AS IDENTITY PRIMARY KEY,
            model_name TEXT NOT NULL,
            provider_id BIGINT NOT NULL
                REFERENCES silver.dim_provider(provider_id),
            is_simulated BOOLEAN NOT NULL,
            created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
            UNIQUE (provider_id, model_name),
            UNIQUE (model_id, provider_id)
        )
    """)

    op.execute("""
        CREATE TABLE silver.fact_inference (
            request_id UUID PRIMARY KEY
                REFERENCES bronze.request_events(request_id),
            provider_id BIGINT NOT NULL
                REFERENCES silver.dim_provider(provider_id),
            model_id BIGINT NOT NULL
                REFERENCES silver.dim_model(model_id),
            prompt_tokens BIGINT NOT NULL
                CHECK (prompt_tokens >= 0),
            completion_tokens BIGINT NOT NULL
                CHECK (completion_tokens >= 0),
            total_tokens BIGINT GENERATED ALWAYS AS (
                prompt_tokens + completion_tokens
            ) STORED,
            latency_ms DOUBLE PRECISION NOT NULL
                CHECK (latency_ms >= 0
                    AND latency_ms < 'Infinity'::float8),
            status_code INTEGER NOT NULL
                CHECK (status_code BETWEEN 200 AND 299),
            fallback_used BOOLEAN NOT NULL DEFAULT FALSE,
            is_simulated BOOLEAN NOT NULL,
            event_time TIMESTAMPTZ NOT NULL,
            processed_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
            FOREIGN KEY (model_id, provider_id)
                REFERENCES silver.dim_model(
                    model_id, provider_id
                )
        )
    """)

    op.execute("""
        CREATE INDEX ix_request_events_event_time
        ON bronze.request_events(event_time)
    """)

    op.execute("""
        CREATE INDEX ix_provider_attempts_request
        ON bronze.provider_attempts(request_id)
    """)

    op.execute("""
        CREATE INDEX ix_fact_inference_event_time
        ON silver.fact_inference(event_time)
    """)

    op.execute("""
        CREATE INDEX ix_fact_inference_provider_time
        ON silver.fact_inference(provider_id, event_time)
    """)


def downgrade():
    op.execute("DROP TABLE silver.fact_inference")
    op.execute("DROP TABLE silver.dim_model")
    op.execute("DROP TABLE silver.dim_provider")
    op.execute("DROP TABLE bronze.provider_attempts")
    op.execute("DROP TABLE bronze.request_events")
    op.execute("DROP SCHEMA gold")
    op.execute("DROP SCHEMA silver")
    op.execute("DROP SCHEMA bronze")
