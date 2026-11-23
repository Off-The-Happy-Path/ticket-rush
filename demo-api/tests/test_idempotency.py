"""Idempotency-Key: the contract, one rule per test. Sequential tests only; the race is in idempotency-key/."""
import pytest

from app.config import settings


@pytest.fixture(autouse=True)
def idem_settings(monkeypatch):
    monkeypatch.setattr(settings, "idemp_no_lock", False)
    monkeypatch.setattr(settings, "idemp_no_fingerprint", False)
    monkeypatch.setattr(settings, "idemp_ttl_seconds", 0)
    from app.idempotency import idem_store
    idem_store.reset()


def reserve(client, key, seat="A-1"):
    return client.post("/reservations", json={"event_id": 3, "seat_id": seat, "customer_id": "fan-1"},
                       headers={"Idempotency-Key": key} if key else {})


def report(client):
    return client.get("/admin/report").json()


def test_same_key_same_request_replays(client):
    first, second = reserve(client, "k1"), reserve(client, "k1")
    assert first.status_code == second.status_code == 201
    assert first.json() == second.json()
    assert second.headers["Idempotent-Replayed"] == "true"
    assert report(client)["reservations_by_idempotency_key"] == {"k1": 1}


def test_same_key_other_request_is_422(client):
    reserve(client, "k1", "A-1")
    other = reserve(client, "k1", "B-1")
    assert other.status_code == 422
    assert other.json()["error"] == "idempotency_key_reused"


def test_without_fingerprint_the_first_answer_comes_back(client, monkeypatch):
    monkeypatch.setattr(settings, "idemp_no_fingerprint", True)
    first = reserve(client, "k1", "A-1")
    other = reserve(client, "k1", "B-1")
    assert other.status_code == 201 and other.json() == first.json()


def test_failed_request_releases_the_key(client):
    assert reserve(client, "k1", "ZZ-99").status_code == 404
    assert reserve(client, "k1", "A-1").status_code == 201


def test_no_header_behaves_as_before(client):
    assert reserve(client, None).status_code == 201
    assert report(client)["idempotency_keys_stored"] == 0


def test_ttl_expires_keys(client, monkeypatch):
    monkeypatch.setattr(settings, "idemp_ttl_seconds", 1)
    reserve(client, "k1")
    assert report(client)["idempotency_keys_stored"] == 1
    from app.idempotency import idem_store
    for record in idem_store.records.values():
        record.stored_at -= 5
    assert report(client)["idempotency_keys_stored"] == 0
