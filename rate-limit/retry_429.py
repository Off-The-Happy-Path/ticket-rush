"""Retry meets 429: 20 fans behind one IP, each with their OWN seat, so only the limiter is in the way.

The fan loop follows retry-storm/fans.py (reserve, then pay). Cells: limiter off; limiter on and the
fan waits Retry-After; limiter on and the fan retries at once. Prints one line per cell.
"""
import asyncio
import json
import os
import subprocess
import time

import httpx

from run import API, BASE, HERE, PORT, PY

FANS = 20
EVENT_ID = 3


async def fan(n, seat, client, retry, stats, start):
    headers = {"X-Forwarded-For": "203.0.113.7"}
    body = {"event_id": EVENT_ID, "seat_id": seat, "customer_id": f"fan-{n:02d}"}
    while True:
        resp = await client.post("/reservations", json=body, headers=headers)
        stats["reservation_posts"] += 1
        if resp.status_code != 429:
            break
        stats["got_429"] += 1
        if retry == "honour":
            await asyncio.sleep(int(resp.headers["Retry-After"]))
    assert resp.status_code == 201, resp.text
    order = await client.post("/orders", json={"reservation_id": resp.json()["id"]}, headers=headers)
    assert order.status_code == 201, order.text
    stats["booked_after_s"].append(round(time.perf_counter() - start, 2))


async def fans(retry):
    stats = {"reservation_posts": 0, "got_429": 0, "booked_after_s": []}
    async with httpx.AsyncClient(base_url=BASE, timeout=30) as client:
        await client.post("/admin/reset")
        seats = (await client.get(f"/events/{EVENT_ID}/seats")).json()["seats"]
        start = time.perf_counter()
        await asyncio.gather(*(fan(n, seats[n]["seat_id"], client, retry, stats, start) for n in range(FANS)))
        report = (await client.get("/admin/report")).json()["events"][EVENT_ID - 1]
    stats["orders"] = report["orders_confirmed"]
    stats["duplicate_holds"] = report["fans_with_duplicate_holds"]
    stats["median_s"] = sorted(stats["booked_after_s"])[FANS // 2 - 1]
    stats["last_s"] = max(stats["booked_after_s"])
    return stats


def run(limit, retry):
    env = {**os.environ, "ADMIN_ENABLED": "true", "RATE_LIMIT": limit, "RATE_LIMIT_RPS": "2",
           "RATE_LIMIT_BURST": "5", "RATE_LIMIT_KEY": "ip"}
    server = subprocess.Popen([str(PY), "-m", "uvicorn", "app.main:app", "--port", str(PORT),
                               "--log-level", "warning", "--no-access-log"], cwd=API, env=env)
    try:
        for _ in range(100):
            try:
                httpx.get(BASE + "/health")
                break
            except httpx.HTTPError:
                time.sleep(0.2)
        return asyncio.run(fans(retry))
    finally:
        server.terminate()
        server.wait()


if __name__ == "__main__":
    results = {}
    for limit, retry in (("off", "honour"), ("on", "honour"), ("on", "immediate")):
        name = "off" if limit == "off" else f"on, {retry}"
        s = results[name] = run(limit, retry)
        print(f"{name:14} | {s['orders']}/{FANS} booked | POST /reservations {s['reservation_posts']:5} | "
              f"429 {s['got_429']:5} | median {s['median_s']} s, last {s['last_s']} s | "
              f"duplicate holds {s['duplicate_holds']}", flush=True)
    (HERE / "results").mkdir(exist_ok=True)
    (HERE / "results" / "retry-429.json").write_text(json.dumps(results, indent=1))
