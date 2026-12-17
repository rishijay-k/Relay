from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


class GovernanceSettings(BaseSettings):
    model_config = SettingsConfigDict(
        env_prefix="RELAY_",
        env_file=".env",
        extra="ignore",
    )

    redis_url: str = "redis://127.0.0.1:6385/0"

    rate_limit_capacity: int = Field(
        default=10,
        ge=1,
        le=10000,
    )

    rate_limit_refill: float = Field(
        default=2.0,
        gt=0,
        le=10000,
        allow_inf_nan=False,
    )


settings = GovernanceSettings()
