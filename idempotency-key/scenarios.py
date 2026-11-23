"""E-009 scenarios. Each one starts ticket-rush with a build, fires real requests, prints what came back.

  python scenarios.py happy    naive correct
  python scenarios.py mismatch naive correct
  python scenarios.py race     naive correct
  python scenarios.py ttl      naive correct
  python scenarios.py late     correct          # retry after the key expired
Nothing is mocked; every line printed is read from a response or from /admin/report.
"""
import asyncio
import json
import sys
import time
from collections import Counter

import httpx

from server import server

EVENT = 3


def reserve(c, seat, key=None, fan="fan-1"):
    return c.post("/reservations", json={"event_id": EVENT, "seat_id": seat, "customer_id": fan},
                  headers={"Idempotency-Key": key} if key else {})


def pay(c, reservation_id, key=None):
    return c.post("/orders", json={"reservation_id": reservation_id},
                  headers={"Idempotency-Key": key} if key else {})


def line(r):
    d = r.json()
    return f"HTTP {r.status_code}  " + json.dumps({k: d[k] for k in ("id", "seat_id", "error") if k in d})


def happy(build):
    print(f"== happy path, build={build}")
    with server(build) as base, httpx.Client(base_url=base) as c:
        c.post("/admin/reset")
        a, b = reserve(c, "A-1", "k-happy-1"), reserve(c, "A-1", "k-happy-1")
        print("reserve #1", line(a))
        print("reserve #2", line(b), " replayed:", b.headers.get("Idempotent-Replayed"))
        o1, o2 = pay(c, a.json()["id"], "k-happy-2"), pay(c, a.json()["id"], "k-happy-2")
        print("pay #1    ", line(o1))
        print("pay #2    ", line(o2), " replayed:", o2.headers.get("Idempotent-Replayed"))
        print("same body twice:", a.json() == b.json() and o1.json() == o2.json())
        rep = c.get("/admin/report").json()
        print("report:", {k: rep[k] for k in ("orders_by_idempotency_key", "duplicate_orders_same_key",
                                               "idempotency_keys_stored")},
              "orders_confirmed:", rep["events"][2]["orders_confirmed"])


def mismatch(build):
    print(f"== same key, different payload, build={build}")
    with server(build) as base, httpx.Client(base_url=base) as c:
        c.post("/admin/reset")
        a = reserve(c, "A-4", "k-mismatch-1")
        b = reserve(c, "B-9", "k-mismatch-1")
        print("reserve A-4, key k-mismatch-1:", line(a))
        print("reserve B-9, same key:        ", line(b))
        seats = {s["seat_id"]: s["status"] for s in c.get(f"/events/{EVENT}/seats").json()["seats"]}
        print("seat status on the server: A-4 =", seats["A-4"], " B-9 =", seats["B-9"])
        # payment variant: two reservations, pay the first with a key, then "pay" the second with the same key
        r1, r2 = reserve(c, "C-1", fan="fan-2"), reserve(c, "C-2", fan="fan-2")
        p1 = pay(c, r1.json()["id"], "k-mismatch-2")
        p2 = pay(c, r2.json()["id"], "k-mismatch-2")
        print("pay reservation C-1, key k-mismatch-2:", line(p1))
        print("pay reservation C-2, same key:        ", line(p2))
        seats = {s["seat_id"]: s["status"] for s in c.get(f"/events/{EVENT}/seats").json()["seats"]}
        print("seat status on the server: C-1 =", seats["C-1"], " C-2 =", seats["C-2"])


async def fire(base, n, path, body, key):
    async with httpx.AsyncClient(base_url=base, limits=httpx.Limits(max_connections=n + 5)) as c:
        return await asyncio.gather(*(c.post(path, json=body, headers={"Idempotency-Key": key}) for _ in range(n)))


def race(build):
    n = 10
    for label, extra in (("orders", {"PAYMENT_LATENCY_MS": 500}),
                         ("reservations, seat lock on", {"DB_LATENCY_MS": 500}),
                         ("reservations, OVERSELL_BUG=true", {"DB_LATENCY_MS": 500, "OVERSELL_BUG": "true"})):
        print(f"== {n} concurrent requests, ONE key, {label}, build={build}")
        with server(build, **extra) as base, httpx.Client(base_url=base) as c:
            c.post("/admin/reset")
            if label == "orders":
                res = reserve(c, "A-1").json()
                path, body = "/orders", {"reservation_id": res["id"]}
            else:
                path, body = "/reservations", {"event_id": EVENT, "seat_id": "A-1", "customer_id": "fan-1"}
            t0 = time.perf_counter()
            replies = asyncio.run(fire(base, n, path, body, "k-race-1"))
            ms = round((time.perf_counter() - t0) * 1000)
            by = Counter(f"{r.status_code} {r.json().get('error', 'created')}" for r in replies)
            print(f"  all {n} sent at once, done in {ms} ms. Answers:", dict(by))
            print("  distinct ids in 201 answers:", len({r.json()['id'] for r in replies if r.status_code == 201}))
            rep = c.get("/admin/report").json()
            keys = ("orders_by_idempotency_key", "duplicate_orders_same_key") if label == "orders" else \
                   ("reservations_by_idempotency_key", "duplicate_reservations_same_key")
            print("  report:", {k: rep[k] for k in keys}, " event 3 orders_confirmed:",
                  rep["events"][2]["orders_confirmed"])


def ttl(build):
    n = 100
    print(f"== {n} requests, one new key each, build={build}")
    ttl_s = "10" if build == "correct" else None
    with server(build, **({"IDEMP_TTL_SECONDS": ttl_s} if ttl_s else {})) as base, httpx.Client(base_url=base) as c:
        c.post("/admin/reset")
        seats = [s["seat_id"] for s in c.get(f"/events/{EVENT}/seats").json()["seats"]][:n]
        for i, seat in enumerate(seats):
            assert reserve(c, seat, f"k-ttl-{i}", fan=f"fan-{i}").status_code == 201
        print("  keys stored right after the run:", c.get("/admin/report").json()["idempotency_keys_stored"],
              f"(IDEMP_TTL_SECONDS={ttl_s or 0})")
        time.sleep(11)
        print("  keys stored 11 s later:         ", c.get("/admin/report").json()["idempotency_keys_stored"])


def late(build):
    print(f"== retry AFTER the key expired (IDEMP_TTL_SECONDS=1), build={build}")
    with server(build, IDEMP_TTL_SECONDS=1) as base, httpx.Client(base_url=base) as c:
        c.post("/admin/reset")
        res = reserve(c, "A-1").json()
        first = pay(c, res["id"], "k-late-1")
        print("pay, key k-late-1:           ", line(first))
        time.sleep(2)
        again = pay(c, res["id"], "k-late-1")
        print("same key, 2 s later (expired):", line(again))
        rep = c.get("/admin/report").json()
        print("report:", {k: rep[k] for k in ("orders_by_idempotency_key", "duplicate_orders_same_key")},
              "orders_confirmed:", rep["events"][2]["orders_confirmed"])


def slow(build):
    """Not dropped, just slow: payment takes 2.5 s, client gives up at 1.0 s, the retry arrives mid-flight."""
    import subprocess
    from pathlib import Path
    from summarize import summarize
    here = Path(__file__).parent
    out = here / "results" / f"slow-{build}.json"
    out.parent.mkdir(exist_ok=True)
    print(f"== slow server (PAYMENT_LATENCY_MS=2500), client timeout 1.0 s, 20 fans, build={build}")
    with server(build, out.with_suffix(".log"), PAYMENT_LATENCY_MS=2500):
        subprocess.run([sys.executable, str(here / "keyed_fans.py"), "--fans", "20", "--out", str(out)], check=True)
    s = summarize(out)
    for k in ("http_calls", "calls_by_outcome", "client_timeouts", "in_progress_answers", "replayed_responses",
              "fans_confirmed", "fans_told_failed", "orders_confirmed", "duplicate_orders_same_key"):
        print(f"  {k}: {s[k]}")
    r = json.loads(out.read_text())
    fan = next((f["id"] for f in r["fans"] if f["outcome"] != "confirmed"), r["fans"][0]["id"])
    print(f"  timeline of {fan} (pay step):")
    for e in r["timeline"]:
        if e["fan"] == fan and "pay" in e["text"] or e["fan"] == fan and "CONFIRMED" in e["text"] or e["fan"] == fan and "GAVE" in e["text"]:
            print("   ", e["at"][11:23], e["text"])


if __name__ == "__main__":
    fn = globals()[sys.argv[1]]
    for b in sys.argv[2:] or ["naive", "correct"]:
        fn(b)
        print()
