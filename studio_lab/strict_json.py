"""Studio-local strict JSON route, identical to the preserved reference boundary.

The optional developer runtime does not install the separate reference package.
"""

import json
from collections.abc import Callable, Coroutine
from typing import Any

from fastapi import HTTPException
from fastapi.routing import APIRoute
from starlette.requests import Request
from starlette.responses import JSONResponse, Response
from starlette.types import ASGIApp, Receive, Scope, Send


def _unique_object(pairs: list[tuple[str, object]]) -> dict[str, object]:
    result: dict[str, object] = {}
    for key, value in pairs:
        if key in result:
            raise ValueError("duplicate_field")
        result[key] = value
    return result


def _invalid_constant(_value: str) -> object:
    raise ValueError("invalid_constant")


def check_depth(text: str) -> None:
    depth = 0
    quoted = escaped = False
    for character in text:
        if quoted:
            if escaped:
                escaped = False
            elif character == "\\":
                escaped = True
            elif character == '"':
                quoted = False
        elif character == '"':
            quoted = True
        elif character in "[{":
            depth += 1
            if depth > 64:
                raise ValueError("json_depth")
        elif character in "]}":
            depth -= 1


def _body_limit(path: str, method: str) -> int:
    parts = path.rstrip("/").split("/")
    if parts[:3] != ["", "api", "logic"]:
        return 65536
    if method == "POST" and parts[3:] == ["assistance", "compare"]:
        return 2 * 1024 * 1024
    if method == "POST" and parts[3:] in (
        ["assistance", "import"],
        ["assistance", "propose"],
        ["assistance", "test"],
    ):
        return 512 * 1024
    if method == "POST" and len(parts) == 6 and parts[3] == "workflows" and parts[5] == "qualify":
        return 512 * 1024
    if method == "PUT" and len(parts) == 5 and parts[3] == "definitions":
        return 512 * 1024
    if method == "POST" and len(parts) == 6 and parts[3] == "definitions" and parts[5] == "test":
        return 2 * 1024 * 1024
    if (
        method == "PUT"
        and len(parts) == 5
        and parts[3] == "workflows"
        or method == "POST"
        and (parts[3:] in (["import"], ["import", "preview"], ["validate"]))
    ):
        return 16 * 1024 * 1024
    return 65536


class BoundedBody:
    def __init__(self, app: ASGIApp):
        self.app = app

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] != "http":
            await self.app(scope, receive, send)
            return
        limit = _body_limit(scope["path"], scope["method"])
        body = bytearray()
        more = True
        while more:
            message = await receive()
            if message["type"] == "http.disconnect":
                return
            chunk = message.get("body", b"")
            if len(body) + len(chunk) > limit:
                response = JSONResponse(
                    {"code": "request_too_large", "message": "The request is too large."},
                    status_code=413,
                    headers={"Cache-Control": "no-store", "X-Content-Type-Options": "nosniff"},
                )
                await response(scope, receive, send)
                return
            body.extend(chunk)
            more = message.get("more_body", False)

        delivered = False

        async def replay() -> dict:
            nonlocal delivered
            if delivered:
                return await receive()
            delivered = True
            return {"type": "http.request", "body": bytes(body), "more_body": False}

        await self.app(scope, replay, send)


class StrictJSONRoute(APIRoute):
    def get_route_handler(self) -> Callable[[Request], Coroutine[Any, Any, Response]]:
        original = super().get_route_handler()

        async def handle(request: Request) -> Response:
            raw = await request.body()
            valid = True
            if raw:
                try:
                    if request.url.path.startswith("/api/logic/"):
                        text = raw.decode("utf-8")
                        check_depth(text)
                        contents: str | bytes = text
                    else:
                        contents = raw
                    json.loads(
                        contents, object_pairs_hook=_unique_object, parse_constant=_invalid_constant
                    )
                except (ValueError, UnicodeError, RecursionError):
                    valid = False
            if not valid:
                raise HTTPException(422, "invalid_request")
            return await original(request)

        return handle
