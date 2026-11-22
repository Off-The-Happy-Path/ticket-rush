"""Runs the unchanged ticket-rush app, wrapped in a tiny ASGI middleware that
measures time spent INSIDE the app (from the app being called to the response
starting) and returns it as the X-Handler-Ms header. Nothing in demo-api is edited.
Time the request waited before the app was called is not counted here, by design.
"""
import time

from app.main import app as inner_app


class HandlerTimer:
    def __init__(self, app):
        self.app = app

    async def __call__(self, scope, receive, send):
        if scope["type"] != "http":
            return await self.app(scope, receive, send)
        start = time.perf_counter()

        async def send_wrapper(message):
            if message["type"] == "http.response.start":
                ms = (time.perf_counter() - start) * 1000
                message["headers"] = list(message.get("headers", [])) + [
                    (b"x-handler-ms", f"{ms:.3f}".encode())
                ]
            await send(message)

        await self.app(scope, receive, send_wrapper)


app = HandlerTimer(inner_app)
