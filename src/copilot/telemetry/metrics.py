"""Prometheus request counter, recorded per route template and status."""

from prometheus_client import Counter
from starlette.routing import Match, Mount
from starlette.types import ASGIApp, Message, Receive, Scope, Send

APP_NAME = "copilot"
UNMATCHED_ROUTE = "unmatched"

HTTP_REQUESTS = Counter(
    "http_requests_total",
    "HTTP requests handled by the copilot API",
    ["app", "route", "status"],
)


class RequestCounterMiddleware:
    def __init__(self, app: ASGIApp) -> None:
        self.app = app

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] != "http":
            await self.app(scope, receive, send)
            return

        status = 500

        async def send_with_status(message: Message) -> None:
            nonlocal status
            if message["type"] == "http.response.start":
                status = message["status"]
            await send(message)

        try:
            await self.app(scope, receive, send_with_status)
        finally:
            HTTP_REQUESTS.labels(
                app=APP_NAME,
                route=_route_template(scope),
                status=str(status),
            ).inc()


def _route_template(scope: Scope) -> str:
    # Starlette stores the application on the scope; match the template, not the raw path.
    for route in scope["app"].routes:
        if isinstance(route, Mount):  # a root static mount matches every path
            continue
        match, _ = route.matches(scope)
        if match == Match.FULL:
            return route.path
    return UNMATCHED_ROUTE
