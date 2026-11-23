"""Idempotency-Key support for POST /reservations and POST /orders.

Send `Idempotency-Key: <opaque string>` and the server treats the key as a contract:
  - same key + same request  -> the first answer is replayed, nothing is written twice
  - same key + other request -> 422 idempotency_key_reused
  - same key while the first request is still running -> 409 idempotency_in_progress
  - keys expire after IDEMP_TTL_SECONDS (0 = never)
Failed requests (any AppError) release the key, so a retry may try again.
Requests without the header behave as before.

Three toggles switch the contract off, one gap at a time (all default off):
  IDEMP_NO_LOCK=true         look up, do the work, then store. No claim before the work.
  IDEMP_NO_FINGERPRINT=true  a reused key replays the first answer whatever the new request says.
  IDEMP_TTL_SECONDS=0        (the default) stored keys are never removed.
"""
import hashlib
import json
import time
from collections import defaultdict
from dataclasses import dataclass, field
from typing import Awaitable, Callable

from fastapi.encoders import jsonable_encoder
from fastapi.responses import JSONResponse

from app.config import settings
from app.errors import AppError


@dataclass
class Record:
    fingerprint: str
    state: str                  # "in_progress" or "done"
    stored_at: float            # time.monotonic() of the claim or the answer
    status: int = 0
    body: dict | None = None


@dataclass
class IdempotencyStore:
    records: dict[tuple[str, str], Record] = field(default_factory=dict)
    # what was really created per key, kept for /admin/report whatever the toggles say
    created: dict[tuple[str, str], list[str]] = field(default_factory=lambda: defaultdict(list))

    def reset(self) -> None:
        self.records.clear()
        self.created.clear()

    def purge_expired(self) -> None:
        ttl = settings.idemp_ttl_seconds
        if ttl <= 0:
            return
        cutoff = time.monotonic() - ttl
        for k in [k for k, r in self.records.items() if r.stored_at < cutoff]:
            del self.records[k]


idem_store = IdempotencyStore()


def fingerprint(path: str, payload: dict) -> str:
    canonical = json.dumps({"path": path, "body": payload}, sort_keys=True, separators=(",", ":"))
    return hashlib.sha256(canonical.encode()).hexdigest()


def _replay(record: Record) -> JSONResponse:
    return JSONResponse(record.body, status_code=record.status, headers={"Idempotent-Replayed": "true"})


async def run_idempotent(path: str, key: str | None, payload: dict, handler: Callable[[], Awaitable]):
    if not key:
        return await handler()

    idem_store.purge_expired()
    k = (path, key)
    fp = fingerprint(path, payload)

    existing = idem_store.records.get(k)
    if existing is not None:
        if not settings.idemp_no_fingerprint and existing.fingerprint != fp:
            raise AppError(422, "idempotency_key_reused", "This Idempotency-Key was used with a different request")
        if existing.state == "in_progress":
            raise AppError(409, "idempotency_in_progress", "The first request with this key is still running")
        return _replay(existing)

    if not settings.idemp_no_lock:
        # Atomic claim: no await between the lookup above and this write, so no other request gets in between.
        idem_store.records[k] = Record(fp, "in_progress", time.monotonic())

    try:
        result = await handler()
    except BaseException:
        if not settings.idemp_no_lock:
            idem_store.records.pop(k, None)     # failed: release the key
        raise

    body = jsonable_encoder(result)
    idem_store.created[k].append(body["id"])
    idem_store.records[k] = Record(fp, "done", time.monotonic(), 201, body)
    return JSONResponse(body, status_code=201)
