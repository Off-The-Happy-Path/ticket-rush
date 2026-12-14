"""Send six reservations from one client as fast as possible and print what comes back (2 rps, burst 5)."""
import os
import subprocess
import time

import httpx

from run import API, BASE, PORT, PY

env = {**os.environ, "ADMIN_ENABLED": "true", "RATE_LIMIT": "on", "RATE_LIMIT_RPS": "2", "RATE_LIMIT_BURST": "5"}
server = subprocess.Popen([str(PY), "-m", "uvicorn", "app.main:app", "--port", str(PORT),
                           "--log-level", "warning", "--no-access-log"], cwd=API, env=env)
try:
    for _ in range(100):
        try:
            httpx.get(BASE + "/health")
            break
        except httpx.HTTPError:
            time.sleep(0.2)
    with httpx.Client(base_url=BASE) as client:
        client.post("/admin/reset")
        for n in range(1, 7):
            r = client.post("/reservations", json={"event_id": 3, "seat_id": f"A-{n}", "customer_id": "fan"})
            extra = f"  Retry-After: {r.headers['Retry-After']}  {r.text}" if r.status_code == 429 else ""
            print(f"POST /reservations A-{n} -> {r.status_code}{extra}")
        report = client.get("/admin/report").json()["events"][2]
        print(f"seats held or sold: {report['seats_unavailable']}")
finally:
    server.terminate()
    server.wait()
