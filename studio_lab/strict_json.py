"""Studio-local strict JSON route, identical to the preserved reference boundary.

The optional developer runtime does not install the separate reference package.
"""

import json
from collections.abc import Callable, Coroutine
from typing import Any

from fastapi import HTTPException
from fastapi.routing import APIRoute
from starlette.requests import Request
from starlette.responses import Response


def _unique_object(pairs: list[tuple[str, object]]) -> dict[str, object]:
    result: dict[str, object] = {}
    for key, value in pairs:
        if key in result:
            raise ValueError("duplicate_field")
        result[key] = value
    return result


def _invalid_constant(_value: str) -> object:
    raise ValueError("invalid_constant")


class StrictJSONRoute(APIRoute):
    def get_route_handler(self) -> Callable[[Request], Coroutine[Any, Any, Response]]:
        original = super().get_route_handler()

        async def handle(request: Request) -> Response:
            raw = await request.body()
            valid = True
            if raw:
                try:
                    json.loads(
                        raw, object_pairs_hook=_unique_object, parse_constant=_invalid_constant
                    )
                except (ValueError, UnicodeError, RecursionError):
                    valid = False
            if not valid:
                raise HTTPException(422, "invalid_request")
            return await original(request)

        return handle
