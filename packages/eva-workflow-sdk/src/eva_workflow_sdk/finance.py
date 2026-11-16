"""Explicit synthetic Finance case operations using an existing Studio session."""

from typing import Any
from urllib.parse import urlencode

from .client import Client, _identifier, _record
from .errors import StudioRequestError


class FinanceClient:
    """Case coordination is separate from generated immutable workflow execution."""

    def __init__(self, client: Client):
        self.client = client

    def _request(
        self, method: str, path: str, shape: dict[str, Any], body: Any = None
    ) -> dict[str, Any]:
        key = body.get("request_key") if isinstance(body, dict) else None
        if key is not None:
            _identifier(key, r"[A-Za-z0-9_-]{8,80}")
        try:
            result = _record(self.client._call(method, "/api/finance" + path, body), shape)
            for field, prefix in (("acr_id", "/cases/"), ("run_id", "/runs/")):
                if field in shape and path.startswith(prefix):
                    expected = path[len(prefix) :].split("/")[0].split("?")[0]
                    if result[field] != expected:
                        raise StudioRequestError("Finance response identity did not match.")
            return result
        except StudioRequestError as error:
            if method != "GET":
                error.mark_dispatched()
                error.request_key = key
            raise

    def policy(self) -> dict[str, Any]:
        return self._request("GET", "/policy", {"policy": dict, "digest": str})

    def cases(self) -> dict[str, Any]:
        return self._request("GET", "/cases", {"cases": list})

    def case(self, acr_id: str) -> dict[str, Any]:
        _identifier(acr_id, r"ACR-[0-9]{1,24}")
        result = self._request("GET", f"/cases/{acr_id}", {"acr_id": str, "generation": int})
        if result["acr_id"] != acr_id:
            raise StudioRequestError("Finance case identity did not match.")
        return result

    def update_case(
        self,
        acr_id: str,
        dossier: dict[str, Any],
        *,
        expected_generation: int,
        request_key: str,
        reason: str | None = None,
    ) -> dict[str, Any]:
        _identifier(acr_id, r"ACR-[0-9]{1,24}")
        if type(expected_generation) is not int or expected_generation < 0:
            raise ValueError("Use a nonnegative case generation.")
        body: dict[str, Any] = {
            "dossier": dossier,
            "expected_generation": expected_generation,
            "request_key": request_key,
        }
        if reason is not None:
            body["reason"] = reason
        return self._request("PUT", f"/cases/{acr_id}", {"acr_id": str, "generation": int}, body)

    def consume(self, run_id: str, *, request_key: str) -> dict[str, Any]:
        _identifier(run_id, r"run_[a-f0-9]{24}")
        return self._request(
            "POST",
            f"/runs/{run_id}/consume",
            {
                "run_id": str,
                "fields": dict,
                "current": bool,
            },
            {"request_key": request_key},
        )

    def append_event(
        self, acr_id: str, event: dict[str, Any], *, request_key: str
    ) -> dict[str, Any]:
        _identifier(acr_id, r"ACR-[0-9]{1,24}")
        return self._request(
            "POST",
            f"/cases/{acr_id}/events",
            {
                "revision": int,
                "sequence": int,
                "status": str,
            },
            {**event, "request_key": request_key},
        )

    def events(self, acr_id: str, *, cursor: str | None = None, limit: int = 40) -> dict[str, Any]:
        _identifier(acr_id, r"ACR-[0-9]{1,24}")
        if type(limit) is not int or not 1 <= limit <= 100:
            raise ValueError("Use a page limit from 1 to 100.")
        query: dict[str, str | int] = {"limit": limit}
        if cursor is not None:
            if not isinstance(cursor, str) or len(cursor) > 128:
                raise ValueError("Use a bounded Finance cursor.")
            query["cursor"] = cursor
        return self._request("GET", f"/cases/{acr_id}/events?{urlencode(query)}", {"events": list})

    def assign(
        self, acr_id: str, assignee: str, *, expected_generation: int, request_key: str
    ) -> dict[str, Any]:
        _identifier(acr_id, r"ACR-[0-9]{1,24}")
        return self._request(
            "POST",
            f"/cases/{acr_id}/assignment",
            {
                "acr_id": str,
                "generation": int,
            },
            {
                "assignee": assignee,
                "expected_generation": expected_generation,
                "request_key": request_key,
            },
        )
