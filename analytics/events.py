from datetime import UTC, datetime
from typing import Literal
from uuid import UUID, uuid4

from pydantic import BaseModel, Field


class ProviderAttemptEvent(BaseModel):
    attempt_id: UUID = Field(default_factory=uuid4)
    provider: str = Field(min_length=1)
    attempt_number: int = Field(gt=0)
    status: Literal["success", "failed", "skipped"]
    latency_ms: float = Field(
        ge=0,
        allow_inf_nan=False,
    )
    error_type: str | None = None


class RequestEvent(BaseModel):
    request_id: UUID = Field(default_factory=uuid4)

    organization_id: UUID | None = None

    requested_model: str = Field(min_length=1)
    served_model: str | None = None
    provider: str | None = None

    status_code: int = Field(ge=100, le=599)

    prompt_tokens: int = Field(default=0, ge=0)
    completion_tokens: int = Field(default=0, ge=0)

    latency_ms: float = Field(
        ge=0,
        allow_inf_nan=False,
    )

    fallback_used: bool = False
    is_simulated: bool

    event_time: datetime = Field(
        default_factory=lambda: datetime.now(UTC)
    )

    attempts: list[ProviderAttemptEvent] = Field(
        default_factory=list
    )

    @property
    def total_tokens(self) -> int:
        return self.prompt_tokens + self.completion_tokens
