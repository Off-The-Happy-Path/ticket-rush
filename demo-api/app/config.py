"""Settings, read once from environment variables."""
import os
from dataclasses import dataclass


def _flag(name: str) -> bool:
    return os.getenv(name, "false").lower() in ("1", "true", "yes")


@dataclass
class Settings:
    oversell_bug: bool        # True = no seat lock, two fans can buy the same seat
    admin_enabled: bool       # True = mount /admin/reset, /admin/report and /admin/freeze
    hold_seconds: int         # how long a reservation holds a seat
    db_latency_ms: int        # simulated database round trip
    payment_latency_ms: int   # simulated payment provider call
    drop_response_after_commit_pct: int  # 0-100: % of successful POST /reservations and /orders whose response is never sent
    drop_seed: int            # makes the dropped requests reproducible
    drop_hold_seconds: float  # how long a dropped response is held before the server gives up
    idemp_no_lock: bool       # True = idempotency keys: look up, do the work, then store (no atomic claim)
    idemp_no_fingerprint: bool  # True = a reused key replays the first answer even if the request differs
    idemp_ttl_seconds: int    # how long a stored key lives; 0 = never expires
    rate_limit: bool          # True = token bucket in front of POST /reservations
    rate_limit_rps: float     # tokens added per second, per client
    rate_limit_burst: int     # bucket size
    rate_limit_key: str       # "ip" or "api_key" (X-Api-Key header)


def load_settings() -> Settings:
    return Settings(
        oversell_bug=_flag("OVERSELL_BUG"),
        admin_enabled=_flag("ADMIN_ENABLED"),
        hold_seconds=int(os.getenv("HOLD_SECONDS", "300")),
        db_latency_ms=int(os.getenv("DB_LATENCY_MS", "50")),
        payment_latency_ms=int(os.getenv("PAYMENT_LATENCY_MS", "200")),
        drop_response_after_commit_pct=max(0, min(100, int(os.getenv("DROP_RESPONSE_AFTER_COMMIT_PCT", "0")))),
        drop_seed=int(os.getenv("DROP_SEED", "0")),
        drop_hold_seconds=float(os.getenv("DROP_HOLD_SECONDS", "5")),
        idemp_no_lock=_flag("IDEMP_NO_LOCK"),
        idemp_no_fingerprint=_flag("IDEMP_NO_FINGERPRINT"),
        idemp_ttl_seconds=max(0, int(os.getenv("IDEMP_TTL_SECONDS", "0"))),
        rate_limit=os.getenv("RATE_LIMIT", "off").lower() in ("on", "1", "true", "yes"),
        rate_limit_rps=float(os.getenv("RATE_LIMIT_RPS", "2")),
        rate_limit_burst=int(os.getenv("RATE_LIMIT_BURST", "5")),
        rate_limit_key=os.getenv("RATE_LIMIT_KEY", "ip"),
    )


settings = load_settings()
