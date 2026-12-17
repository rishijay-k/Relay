from contextlib import asynccontextmanager
from datetime import UTC, datetime

from fastapi import FastAPI

from analytics.predictive.history import ForecastHistoryService
from analytics.tenant_usage import TenantUsageService
from analytics.writer import EventWriter
from database.pool import create_database_pool
from gateway.analytics_routes import router as analytics_router
from gateway.dashboard_routes import router as dashboard_router
from gateway.predictive_routes import router as predictive_router
from gateway.routes import router
from governance.service import create_rate_limiter
from governance.tenant_limiter import TenantRateLimiter
from governance.token_budget import TokenBudgetService
from security.authentication import AuthenticationService


@asynccontextmanager
async def lifespan(app: FastAPI):
    client, _ = create_rate_limiter()

    app.state.rate_limiter = TenantRateLimiter(client)
    app.state.event_writer = None
    app.state.authentication_service = None
    app.state.forecast_history_service = None
    app.state.tenant_usage_service = None
    app.state.token_budget_service = None

    pool = None

    try:
        pool = create_database_pool()
        await pool.open(wait=True, timeout=10)

        app.state.event_writer = EventWriter(pool)
        app.state.authentication_service = AuthenticationService(pool)
        app.state.forecast_history_service = ForecastHistoryService(pool)
        app.state.tenant_usage_service = TenantUsageService(pool)
        app.state.token_budget_service = TokenBudgetService(pool)

        yield

    finally:
        app.state.rate_limiter = None
        app.state.event_writer = None
        app.state.authentication_service = None
        app.state.forecast_history_service = None
        app.state.tenant_usage_service = None
        app.state.token_budget_service = None

        try:
            if pool is not None:
                await pool.close()
        finally:
            await client.aclose()


app = FastAPI(
    lifespan=lifespan,
    title="Relay",
    description="Intelligent LLM Gateway and AI Infrastructure Platform",
    version="0.1.0",
)


@app.get("/")
async def root():
    return {
        "project": "Relay",
        "description": "Intelligent LLM Gateway",
        "developer": "Rishijay S Kocher",
        "portfolio": "https://rishijay.com",
        "version": "0.1.0",
    }


@app.get("/health")
async def health():
    return {
        "status": "healthy",
        "service": "relay-gateway",
        "timestamp": datetime.now(UTC).isoformat(),
    }


app.include_router(router)
app.include_router(analytics_router)
app.include_router(predictive_router)
app.include_router(dashboard_router)
