"""p95 demo load: every worker logs EVERY request to its own CSV (raw-log method).

Env per worker process:
  WORKER_ID  w1..w4          (file name and column)
  PROFILE    mixed | browse | buy
  RUN_DIR    folder for raw logs
  SEED       base seed (worker seed = SEED + worker number)
"""
import csv
import os
import random
import time

import requests
from locust import HttpUser, between, events, task
from locust.runners import WorkerRunner

WORKER_ID = os.environ.get("WORKER_ID", "master")
PROFILE = os.environ.get("PROFILE", "mixed")
RUN_DIR = os.environ.get("RUN_DIR", "raw")
SEED = int(os.environ.get("SEED", "8"))
BIG_SHOW = 3  # 1000 seats

_rng = random.Random(SEED + (int(WORKER_ID[1:]) if WORKER_ID.startswith("w") else 0))
_file = None
_writer = None


def _open():
    global _file, _writer
    os.makedirs(RUN_DIR, exist_ok=True)
    _file = open(os.path.join(RUN_DIR, f"{WORKER_ID}.csv"), "w", newline="")
    _writer = csv.writer(_file)
    _writer.writerow(["ts", "worker", "profile", "endpoint", "status", "client_ms", "handler_ms"])


@events.request.add_listener
def log_request(request_type, name, response_time, response, exception, **kw):
    if _writer is None:
        return
    status = getattr(response, "status_code", 0)
    handler = response.headers.get("X-Handler-Ms", "") if response is not None else ""
    _writer.writerow([f"{time.time():.3f}", WORKER_ID, PROFILE, f"{request_type} {name}",
                      status, f"{response_time:.3f}", handler])


@events.init.add_listener
def on_init(environment, **kw):
    if not environment.parsed_options or not getattr(environment.parsed_options, "master", False):
        _open()


@events.quitting.add_listener
def on_quit(environment, **kw):
    if _file:
        _file.close()


@events.test_start.add_listener
def reset_data(environment, **kw):
    if isinstance(environment.runner, WorkerRunner):
        return
    requests.post(f"{environment.host}/admin/reset", json={"sale_opens_in_seconds": 0}).raise_for_status()


class Fan(HttpUser):
    wait_time = between(0.5, 1.5)

    def _browse(self):
        self.client.get("/events")
        self.client.get(f"/events/{_rng.randint(1, 3)}/seats", name="/events/[id]/seats")

    def _buy(self):
        seat = f"{_rng.choice('ABCDEFGHIJKLMNOPQRST')}-{_rng.randint(1, 50)}"
        body = {"event_id": BIG_SHOW, "seat_id": seat, "customer_id": f"fan-{id(self)}"}
        with self.client.post("/reservations", json=body, catch_response=True) as r:
            if r.status_code == 409:
                r.success()
                return
        if r.status_code == 201:
            self.client.post("/orders", json={"reservation_id": r.json()["id"]})

    @task
    def act(self):
        if PROFILE == "browse":
            self._browse()
        elif PROFILE == "buy":
            self._buy()
        else:  # mixed: same on every worker
            self._buy() if _rng.random() < 0.3 else self._browse()
