"""Token bucket in front of POST /reservations. In memory, one process only."""
import json
import math
import threading
import time

from app.config import settings


class TokenBuckets:
    def __init__(self, rps: float, burst: int) -> None:
        self.rps = rps
        self.burst = burst
        self.buckets: dict[str, tuple[float, float]] = {}   # key -> (tokens, last refill)
        self.lock = threading.Lock()

    def take(self, key: str) -> float:
        """Take one token. Returns 0 if allowed, else seconds until the next token."""
        with self.lock:                                     # refill and deduct as one step
            now = time.monotonic()
            tokens, last = self.buckets.get(key, (self.burst, now))
            tokens = min(self.burst, tokens + (now - last) * self.rps)
            if tokens >= 1:
                self.buckets[key] = (tokens - 1, now)
                return 0
            self.buckets[key] = (tokens, now)
            return (1 - tokens) / self.rps


class Counters:
    def reset(self) -> None:
        self.requests = self.reservation_posts = self.rejected = 0
        self.cpu_start = time.process_time()

    def snapshot(self) -> dict:
        return {"requests": self.requests, "reservation_posts": self.reservation_posts,
                "rejected_429": self.rejected,
                "reservation_posts_handled": self.reservation_posts - self.rejected,
                "server_cpu_s": round(time.process_time() - self.cpu_start, 2)}


buckets = TokenBuckets(settings.rate_limit_rps, settings.rate_limit_burst)
counters = Counters()
counters.reset()


def client_key(scope) -> str:
    headers = dict(scope["headers"])
    if settings.rate_limit_key == "api_key" and b"x-api-key" in headers:
        return "key:" + headers[b"x-api-key"].decode()
    # X-Forwarded-For is how the demo simulates different IPs on one machine.
    # A real server may only trust it when its own proxy sets it.
    forwarded = headers.get(b"x-forwarded-for")
    return "ip:" + (forwarded.decode().split(",")[0].strip() if forwarded else scope["client"][0])


class RateLimit:
    def __init__(self, app) -> None:
        self.app = app

    async def __call__(self, scope, receive, send):
        if scope["type"] != "http" or scope["path"].startswith("/admin"):
            return await self.app(scope, receive, send)
        counters.requests += 1
        if scope["method"] == "POST" and scope["path"] == "/reservations":
            counters.reservation_posts += 1
            if settings.rate_limit:
                wait = buckets.take(client_key(scope))
                if wait:
                    counters.rejected += 1
                    return await too_many(send, wait)
        await self.app(scope, receive, send)


async def too_many(send, wait: float) -> None:
    seconds = max(1, math.ceil(wait))                       # Retry-After takes whole seconds
    body = json.dumps({"error": "rate_limited", "message": f"Too many requests, retry in {seconds} s"}).encode()
    await send({"type": "http.response.start", "status": 429, "headers": [
        (b"content-type", b"application/json"),
        (b"content-length", str(len(body)).encode()),
        (b"retry-after", str(seconds).encode()),
    ]})
    await send({"type": "http.response.body", "body": body})
