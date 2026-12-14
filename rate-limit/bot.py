"""One aggressive client: N parallel loops, no think time, retries a 429 at once. Simulated.

All loops share one IP. --keys 1 also shares one API key; --keys N gives each loop its own key.
It buys every seat it can get, until the show is sold out or the time is up.
"""
import argparse
import asyncio
import json
import random
import time

import httpx


async def loop(n, client, args, stats, deadline):
    headers = {"X-Forwarded-For": "198.51.100.66", "X-Api-Key": f"bot-key-{n % args.keys}"}
    while time.time() < deadline:
        try:
            found = (await client.get("/events/1/seats", params={"status": "available"},
                                      headers=headers)).json()["seats"]
            stats["requests"] += 1
            if not found:
                return
            pick = found if args.any_seat else found[:5]
            body = {"event_id": 1, "seat_id": random.choice(pick)["seat_id"], "customer_id": "bot"}
            resp = await client.post("/reservations", json=body, headers=headers)
            stats["requests"] += 1
            while resp.status_code == 429 and time.time() < deadline:
                stats["got_429"] += 1
                if args.fresh:
                    break                           # read the seat map again, then try a new seat
                resp = await client.post("/reservations", json=body, headers=headers)
                stats["requests"] += 1
            if resp.status_code == 201:
                order = await client.post("/orders", json={"reservation_id": resp.json()["id"]}, headers=headers)
                stats["requests"] += 1
                stats["tickets"] += order.status_code == 201
        except httpx.HTTPError:
            stats["errors"] += 1


async def main():
    p = argparse.ArgumentParser()
    p.add_argument("--base", default="http://127.0.0.1:8000")
    p.add_argument("--loops", type=int, default=20)
    p.add_argument("--keys", type=int, default=1)
    p.add_argument("--seconds", type=float, default=35)
    p.add_argument("--any-seat", action="store_true", help="pick any free seat, not one of the front five")
    p.add_argument("--fresh", action="store_true", help="after a 429, re-read the seat map before retrying")
    p.add_argument("--out", required=True)
    args = p.parse_args()
    stats = {"requests": 0, "got_429": 0, "tickets": 0, "errors": 0}
    async with httpx.AsyncClient(base_url=args.base, timeout=30) as client:
        deadline = time.time() + args.seconds
        await asyncio.gather(*(loop(n, client, args, stats, deadline) for n in range(args.loops)))
    with open(args.out, "w") as fh:
        json.dump(stats, fh)


asyncio.run(main())
