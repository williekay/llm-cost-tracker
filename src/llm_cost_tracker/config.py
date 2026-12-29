"""Configuration from environment variables, validated at startup."""
from __future__ import annotations

import os
from dataclasses import dataclass

from .errors import ConfigError


def _num(env, name, default, cast):
    raw = env.get(name)
    if raw is None or raw == "":
        return default
    try:
        return cast(raw)
    except ValueError as exc:
        raise ConfigError(f"{name} must be a number, got {raw!r}") from exc


@dataclass(frozen=True)
class Settings:
    database_path: str = "llm-cost-tracker.db"
    prices_path: str = ""          # optional JSON price table; sample if empty
    budget_warn_at: float = 0.8
    log_level: str = "WARNING"

    def __post_init__(self):
        if not (0.0 < self.budget_warn_at <= 1.0):
            raise ConfigError("budget_warn_at must be in (0, 1]")

    @classmethod
    def from_env(cls, env=None):
        env = os.environ if env is None else env
        return cls(
            database_path=env.get("LCT_DATABASE_PATH", "llm-cost-tracker.db"),
            prices_path=env.get("LCT_PRICES_PATH", ""),
            budget_warn_at=_num(env, "LCT_BUDGET_WARN_AT", 0.8, float),
            log_level=env.get("LCT_LOG_LEVEL", "WARNING"),
        )
