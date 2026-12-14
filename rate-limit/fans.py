"""Locust fans for the 10:00 sale, with a limiter in the way. Started by run.py.

FairFan: the RushFan behaviour from load-tests/ticket_rush.py, one (simulated) IP and API key each.
SharedFan: the same fan, but the whole group sends one X-Forwarded-For address (a simulated shared IP).
RETRY_429=honour waits Retry-After seconds; RETRY_429=immediate retries the POST at once.
"""
import json
import os
import random
import time
from itertools import count

from locust import HttpUser, between, events, task
from locust.exception import StopUser

HOT_SHOW = 1
FANS = int(os.getenv("FANS", "480"))
SHARED = int(os.getenv("SHARED", "20"))
RETRY = os.getenv("RETRY_429", "honour")
OUT = os.getenv("OUT", "fans.json")

numbers = count()
fans = []
samples = []      # (group, method, status, milliseconds, after_sale_opened)
opens_at = float(os.getenv("OPENS_AT", "0"))


class Fan(HttpUser):
    abstract = True
    wait_time = between(0.5, 1)
    group = ""

    def on_start(self):
        n = next(numbers)
        ip = "203.0.113.7" if self.group == "shared" else f"10.0.{n // 250}.{n % 250 + 1}"
        self.client.headers.update({"X-Forwarded-For": ip, "X-Api-Key": f"fan-key-{n}"})
        self.me = {"group": self.group, "id": f"fan-{n:03d}", "ticket": False, "ticket_after_s": None,
                   "got_429": 0}
        fans.append(self.me)

    def call(self, method, path, name, **kwargs):
        start = time.perf_counter()
        with self.client.request(method, path, name=f"{self.group} {name}", catch_response=True,
                                 timeout=30, **kwargs) as response:
            ms = (time.perf_counter() - start) * 1000
            samples.append((self.group, method, response.status_code, ms, time.time() >= opens_at))
            if response.status_code in (200, 201, 403, 409):
                response.success()                  # normal answers in a ticket sale
        return response

    @task
    def buy_best_seat(self):
        found = self.call("GET", f"/events/{HOT_SHOW}/seats", "GET /seats", params={"status": "available"})
        if found.status_code != 200:
            return
        seats = found.json()["seats"]
        if not seats:
            raise StopUser()                        # sold out: go home
        seat_id = random.choice(seats[:5])["seat_id"]
        body = {"event_id": HOT_SHOW, "seat_id": seat_id, "customer_id": self.me["id"]}

        reservation = self.call("POST", "/reservations", "POST /reservations", json=body)
        while reservation.status_code == 429:
            self.me["got_429"] += 1
            if RETRY != "immediate":
                time.sleep(int(reservation.headers["Retry-After"]))
            if RETRY == "refresh":
                return                              # wait, then look at the seat map again
            reservation = self.call("POST", "/reservations", "POST /reservations", json=body)

        if reservation.status_code == 201:
            order = self.call("POST", "/orders", "POST /orders", json={"reservation_id": reservation.json()["id"]})
            if order.status_code == 201:
                self.me.update(ticket=True, ticket_after_s=round(time.time() - opens_at, 2))
                raise StopUser()                    # got a ticket: done


class FairFan(Fan):
    group = "fair"
    fixed_count = FANS


class SharedFan(Fan):
    group = "shared"
    fixed_count = SHARED


if not SHARED:
    del SharedFan


@events.quitting.add_listener
def save(environment, **kwargs):
    with open(OUT, "w") as fh:
        json.dump({"fans": fans, "samples": samples}, fh)
