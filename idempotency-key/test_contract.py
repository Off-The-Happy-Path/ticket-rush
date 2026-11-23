"""The idempotency contract as three tests. Run against a live ticket-rush: python go.py run_tests.py naive correct

The 3-line test for the video is test_same_key_at_the_same_time.
"""
import asyncio
import os

import httpx
import pytest

BASE = os.getenv("API_BASE", "http://127.0.0.1:8000")
EVENT = 3


@pytest.fixture
def api():
    with httpx.Client(base_url=BASE) as c:
        c.post("/admin/reset")
        yield c


def hold(api, seat, fan="fan-1"):
    return api.post("/reservations", json={"event_id": EVENT, "seat_id": seat, "customer_id": fan}).json()["id"]


async def fire(n, path, body, key):
    async with httpx.AsyncClient(base_url=BASE, limits=httpx.Limits(max_connections=n + 5)) as c:
        return await asyncio.gather(*(c.post(path, json=body, headers={"Idempotency-Key": key}) for _ in range(n)))


def test_same_key_same_payload_one_order(api):
    res = hold(api, "A-1")
    a = api.post("/orders", json={"reservation_id": res}, headers={"Idempotency-Key": "k-1"})
    b = api.post("/orders", json={"reservation_id": res}, headers={"Idempotency-Key": "k-1"})
    assert a.status_code == b.status_code == 201 and a.json() == b.json()


def test_same_key_different_payload_is_rejected(api):
    a, b = hold(api, "A-1"), hold(api, "A-2")
    api.post("/orders", json={"reservation_id": a}, headers={"Idempotency-Key": "k-1"})
    other = api.post("/orders", json={"reservation_id": b}, headers={"Idempotency-Key": "k-1"})
    assert other.status_code == 422


def test_same_key_at_the_same_time(api):
    replies = asyncio.run(fire(10, "/orders", {"reservation_id": hold(api, "A-1")}, "k-1"))
    assert {r.json().get("error") for r in replies if r.status_code != 201} <= {"idempotency_in_progress"}
    assert len({r.json()["id"] for r in replies if r.status_code == 201}) == 1
