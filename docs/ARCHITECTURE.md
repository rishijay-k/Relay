# Relay — System Architecture

## 1. Architectural objective

Relay integrates AI inference, distributed governance,
analytical data processing and operational intelligence.

The architecture separates request execution, resource
governance, telemetry and analytical investigation.

## 2. Request execution

An authenticated inference request passes through:

1. Request validation.
2. Organization authentication and authorization.
3. Redis-backed organization rate limiting.
4. Transactional token reservation.
5. Provider selection and resilience controls.
6. Model inference.
7. Token settlement.
8. Successful-request telemetry persistence.

Interrupted requests may retain reservations when actual
consumption cannot be determined.

## 3. Routing and resilience

The routing engine implements configured provider chains,
bounded retries, exponential backoff, deadlines and
circuit breaker protection.

Circuit breakers support closed, open and half-open states.

Qwen3 and Gemma3 share an Ollama runtime and therefore
do not represent independent infrastructure failure domains.

## 4. Distributed resource governance

Redis executes an atomic Lua token bucket using server time.

PostgreSQL maintains daily organization token budgets,
reservations, settlement records and recovery records.

Admission control uses estimated token requirements.
Actual token consumption may exceed the initial estimate.

## 5. Data engineering architecture

| Layer | Responsibility |
|---|---|
| Bronze | Raw request and provider-attempt telemetry |
| Silver | Validated analytical inference facts |
| Gold | Usage and performance aggregations |
| Ops | Pipeline execution records |
| Security | Organizations, policies and resource accounting |

Silver ingestion uses idempotent insertion.

Gold transformations aggregate hourly usage, daily usage
and provider performance.

Pipeline orchestration uses PostgreSQL advisory locks.
Data quality checks reconcile analytical counts and totals.

Tenant-facing analytics use authenticated organization
filters against Bronze telemetry.

## 6. Predictive intelligence

Usage forecasting uses a seven-day rolling mean with
historical backtesting and mean absolute error.

Anomaly detection uses median and median absolute deviation.

Latency forecasting evaluates completed daily p95
observations and service-level risk.

Insufficient historical evidence produces an explicit
insufficient-data response rather than fabricated forecasts.

## 7. Agentic AI

The investigation engine supports budget, performance
and full operational workflows.

The tool orchestrator executes predefined analytical tools
and checks organization consistency.

Optional local LLM reasoning prioritizes multiple findings.
Model output is constrained and validated.

Invalid outputs fall back to deterministic ordering.

No automatic infrastructure remediation is permitted.
Optional inference calls still consume governed resources.

## 8. Executive dashboard

The dashboard uses authenticated same-origin API requests.

It displays usage, forecast readiness, budget risk,
anomaly status and operational findings.

A nonce-based Content Security Policy restricts script
and style execution.

API credentials are not embedded in dashboard source.

## 9. Accounting integrity and recovery

Ledger auditing compares reserved and consumed token
balances with underlying reservation records.

Reservations older than 15 minutes are flagged for review.

Age alone does not authorize a refund.

Operator-controlled recovery records actual consumption,
operator identity and an evidence reference atomically.

Recovery assumes trusted database access and manual
verification that inference is no longer active.

## 10. Continuous integration

GitHub Actions is configured to perform:

- Dependency installation.
- Ruff code quality checks.
- Isolated Redis and PostgreSQL startup.
- Alembic migrations.
- Automated regression testing.
- Analytical reconciliation.
- Token ledger auditing.

Hosted execution requires verification after publication.

## 11. Future production extensions

- Independent cloud inference providers.
- Distributed circuit breaker state.
- Database row-level security.
- Complete unsuccessful-attempt accounting.
- Incremental analytical processing.
- Consistent analytical snapshots.
- Stronger recovery authorization.
- Production monitoring and load testing.
- External security assessment.
- Automated deployment.

---

Designed and developed by Rishijay S Kocher.

https://rishijay.com
