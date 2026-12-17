# Relay

### Intelligent LLM Gateway & AI Infrastructure Platform

Govern inference. Understand consumption. Anticipate risk.

Developed by [Rishijay S Kocher](https://rishijay.com).

## Overview

Relay is an independently developed AI infrastructure platform
combining intelligent LLM routing, distributed resource governance,
data engineering, predictive analytics and agentic AI.

It treats AI inference as a measurable, governed and observable
infrastructure workload rather than an isolated API call.

## Core capabilities

| Capability | Implementation |
|---|---|
| AI Gateway | OpenAI-compatible API |
| Routing | Provider selection and fallback |
| Resilience | Retries, deadlines and circuit breakers |
| Local Inference | Ollama, Qwen3 and Gemma3 |
| Rate Limiting | Distributed Redis and atomic Lua |
| Authentication | Organization API keys and RBAC |
| Token Governance | Transactional reservations and settlement |
| Data Architecture | Bronze, Silver and Gold |
| Data Processing | Scheduled analytical pipelines |
| Data Quality | Reconciliation and integrity checks |
| Predictive Analytics | Usage and latency forecasting |
| Anomaly Detection | Median and MAD-based detection |
| Agentic AI | Bounded analytical investigations |
| LLM Reasoning | Validated finding prioritization |
| Operations | Token ledger auditing and recovery |
| Dashboard | Authenticated operational analytics |
| CI | GitHub Actions |

## Architecture

```mermaid
flowchart TD
    A[Client] --> B[Relay API Gateway]
    B --> C[Authentication and Authorization]
    C --> D[Redis Rate Limiting]
    D --> E[PostgreSQL Token Budget]
    E --> F[Intelligent Routing]
    F --> G[Ollama and Simulated Providers]
    G --> H[Settlement and Telemetry]
    H --> I[Bronze]
    I --> J[Silver]
    J --> K[Gold]
    I --> L[Predictive Analytics]
    L --> M[Agentic Investigation]
    L --> N[Executive Dashboard]
    M --> N
```

Read the detailed [architecture documentation](docs/ARCHITECTURE.md).

## Technology stack

Python, FastAPI, PostgreSQL, Redis, Lua, SQLAlchemy,
Alembic, Ollama, Docker Compose, Pytest, Ruff,
JavaScript and GitHub Actions.

## Local setup

Prerequisites: Python 3.15, Docker Compose and optionally Ollama.

```sh
python3.15 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
```

Create a private local environment configuration:

```sh
python - <<'PY'
import secrets
from pathlib import Path

path = Path(".env")

if not path.exists():
    with path.open("x") as file:
        path.chmod(0o600)
        file.write(
            "RELAY_POSTGRES_USER=relay\n"
            "RELAY_POSTGRES_DB=relay\n"
            f"RELAY_POSTGRES_PASSWORD={secrets.token_hex(32)}\n"
            "RELAY_POSTGRES_HOST=127.0.0.1\n"
            "RELAY_POSTGRES_PORT=5438\n"
            "RELAY_REDIS_URL=redis://127.0.0.1:6385/0\n"
        )
PY
```

Initialize the infrastructure:

```sh
docker compose up -d --wait
python -m alembic upgrade head
python -m scripts.provision_dev_key
```

For real local inference, start Ollama and install the models:

```sh
ollama pull qwen3:1.7b
ollama pull gemma3:4b
```

Start the gateway:

```sh
python -m uvicorn gateway.main:app \
  --host 127.0.0.1 --port 8010
```

## Interfaces

| Interface | URL |
|---|---|
| Dashboard | http://127.0.0.1:8010/dashboard |
| API documentation | http://127.0.0.1:8010/docs |
| Health | http://127.0.0.1:8010/health |

Authenticate using the locally provisioned Relay API key.

## API endpoints

- POST /v1/chat/completions
- GET /v1/providers/status
- GET /v1/analytics/usage
- GET /v1/analytics/forecast
- GET /v1/analytics/anomalies
- GET /v1/analytics/latency-forecast
- GET /v1/analytics/investigation

## Agentic investigations

```sh
python -m scripts.run_workflow --focus budget
python -m scripts.run_workflow --focus performance
python -m scripts.run_workflow --focus full
```

Investigations use bounded analytical tools and validated
reasoning. Automatic infrastructure remediation is disabled.

## Operational auditing

```sh
python -m scripts.audit_token_ledger
python -m scripts.recover_reservation list
```

Recovery requires explicit operator approval and verified
consumption evidence.

## Testing

```sh
python -m ruff check \
  gateway providers routing governance \
  database analytics migrations security \
  agents scripts tests

RELAY_INTEGRATION_TESTS=1 python -m pytest -q
```

Verified development results:

- 176 passing automated tests.
- Zero Ruff lint errors.
- Zero token ledger mismatches.
- Authenticated dashboard verified.
- Real local LLM inference verified.

These results are development checkpoints, not production
performance benchmarks.

## Current limitations

Relay is a functional, production-oriented portfolio project.

- Local models and simulated providers.
- Process-local circuit breakers.
- Application-level tenant isolation without database RLS.
- Full-refresh analytical aggregations.
- Forecast accuracy on production workloads is unverified.
- Incomplete accounting for unsuccessful provider attempts.
- Manual verification of reservation recovery evidence.
- Hosted CI execution remains unverified.
- No independent security assessment or production deployment.

## Author

**Rishijay S Kocher**

Data Engineering | AI Infrastructure | Distributed Systems

- Website: https://rishijay.com
- GitHub: https://github.com/rishijay-k
