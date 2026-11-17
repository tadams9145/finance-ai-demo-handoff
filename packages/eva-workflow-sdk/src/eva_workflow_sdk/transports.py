"""Explicit, dependency-free HTTP transport for a local synthetic Studio."""

import http.client
import json as json_codec
import re
import socket
import time
from dataclasses import dataclass
from datetime import UTC
from email.utils import parsedate_to_datetime
from threading import RLock, Timer
from types import TracebackType
from typing import Any, Self
from urllib.parse import urlsplit

from .errors import StudioRequestError
from .event_models import EVENT_CURSOR_PATTERN

_MAX_RESPONSE = 8 * 1024 * 1024
_SESSION_PATHS = {"/api/session", "/api/session/identity"}
_EVENT_PATH = r"/api/(?:runs/run_[a-f0-9]{24}|finance/cases/ACR-[0-9]{1,24})/events"
_RECONCILE_PATH = r"/api/logic/runs/run_[a-f0-9]{24}/reconcile"
_RECONCILE_QUERY = r"node_id=[a-z][a-z0-9_.-]{0,63}"
_EVENT_QUERY = rf"limit=(?:[1-9][0-9]?|100)(?:&cursor={EVENT_CURSOR_PATTERN[1:-1]})?"


@dataclass(frozen=True)
class _Response:
    status_code: int
    body: bytes

    def json(self) -> Any:
        return json_codec.loads(self.body)


def _expiration(attributes: dict[str, str], now: float) -> float:
    age = attributes.get("max-age", "")
    if re.fullmatch(r"-?[0-9]+", age):
        try:
            return now + int(age)
        except (OverflowError, ValueError):
            return now
    if "expires" not in attributes:
        return float("inf")
    try:
        expiry = parsedate_to_datetime(attributes["expires"])
        if expiry.tzinfo is None:
            expiry = expiry.replace(tzinfo=UTC)
        return expiry.timestamp()
    except (OverflowError, ValueError, OSError):
        return now


class _Deadline:
    def __init__(self, timeout: float):
        self.end = time.monotonic() + timeout
        self.socket: socket.socket | None = None
        self._expired = False

    def remaining(self) -> float:
        seconds = self.end - time.monotonic()
        if self._expired or seconds <= 0:
            raise TimeoutError("The Studio request timed out.")
        return seconds

    def _interrupt(self) -> None:
        self._expired = True
        if self.socket is not None:
            try:
                self.socket.shutdown(socket.SHUT_RDWR)
            except OSError:
                pass

    def __enter__(self) -> Self:
        self._timer = Timer(self.remaining(), self._interrupt)
        self._timer.start()
        return self

    def __exit__(
        self,
        exc_type: type[BaseException] | None,
        exc_value: BaseException | None,
        traceback: TracebackType | None,
    ) -> None:
        self._timer.cancel()
        self._timer.join()


class _LoopbackConnection(http.client.HTTPConnection):
    def __init__(self, host: str, port: int, *, deadline: _Deadline):
        super().__init__(host, port, timeout=deadline.remaining())
        self.deadline = deadline

    def connect(self) -> None:
        # The origin is already a numeric loopback address. No resolver is needed.
        family = socket.AF_INET6 if self.host == "::1" else socket.AF_INET
        connection = socket.socket(family, socket.SOCK_STREAM)
        self.sock = self.deadline.socket = connection
        connection.settimeout(self.deadline.remaining())
        connection.connect((self.host, self.port))
        self.deadline.remaining()


class LoopbackTransport:
    """A private Studio cookie and a fresh connection for each request."""

    def __init__(self, base_url: str, *, timeout: float = 5, _budget_end: float | None = None):
        if (
            re.fullmatch(r"http://(?:127\.0\.0\.1|\[::1\]|localhost):[0-9]{1,5}/?", base_url)
            is None
        ):
            raise ValueError("Use an explicit HTTP loopback origin and port.")
        origin = urlsplit(base_url)
        try:
            port = origin.port
        except ValueError:
            raise ValueError("Use an explicit HTTP loopback origin and port.") from None
        if port is None or not 1024 <= port <= 65535:
            raise ValueError("Use an explicit HTTP loopback origin and port.")
        if type(timeout) not in (float, int) or not 0.01 <= timeout <= 300:
            raise ValueError("Use an HTTP timeout between 0.01 and 300 seconds.")
        hostname = origin.hostname
        assert hostname is not None
        self._host = "127.0.0.1" if hostname == "localhost" else hostname
        self._port = port
        self._timeout = timeout
        self._budget_end = _budget_end
        self._cookie: tuple[str, float] | None = None
        self._closed = False
        self._lock = RLock()

    def request(
        self,
        method: str,
        url: str,
        *,
        json: Any,
        headers: dict[str, str],
        follow_redirects: bool = False,
    ) -> _Response:
        path, marker, query = url.partition("?")
        if (
            follow_redirects
            or method not in {"GET", "POST", "PUT"}
            or re.fullmatch(r"/api/[a-zA-Z0-9_./-]+", path) is None
            or any(part in {"", ".", ".."} for part in path[1:].split("/"))
            or (
                marker
                and (
                    method != "GET"
                    or not (
                        (re.fullmatch(_EVENT_PATH, path) and re.fullmatch(_EVENT_QUERY, query))
                        or (
                            re.fullmatch(_RECONCILE_PATH, path)
                            and re.fullmatch(_RECONCILE_QUERY, query)
                        )
                    )
                )
            )
        ):
            raise ValueError("Use a local Studio API path without redirects.")
        timeout = self._timeout
        if self._budget_end is not None:
            timeout = min(timeout, self._budget_end - time.monotonic())
        deadline = _Deadline(timeout)
        csrf = headers.get("x-studio-csrf", "")
        if re.fullmatch(r"[A-Za-z0-9_-]{0,256}", csrf) is None:
            raise ValueError("Invalid Studio CSRF header.")
        body = None if json is None else json_codec.dumps(json, allow_nan=False).encode("utf-8")
        outgoing = {"Accept": "application/json", "x-studio-csrf": csrf}
        if body is not None:
            outgoing["Content-Type"] = "application/json"
        if not self._lock.acquire(timeout=deadline.remaining()):
            raise TimeoutError("The Studio request timed out.")
        try:
            if self._closed:
                raise StudioRequestError(
                    "The Studio transport is closed.", code="client_closed", outcome="not_sent"
                )
            if self._cookie is not None:
                token, expiration = self._cookie
                if expiration > time.time():
                    outgoing["Cookie"] = f"studio_session={token}"
                else:
                    self._cookie = None
            with deadline:
                connection = _LoopbackConnection(self._host, self._port, deadline=deadline)
                response = None
                timed_out = False
                try:
                    connection.request(method, url, body=body, headers=outgoing)
                    response = connection.getresponse()
                    raw = response.read(_MAX_RESPONSE + 1)
                    deadline.remaining()
                    if len(raw) > _MAX_RESPONSE:
                        raise ValueError("The Studio response exceeded the transport limit.")
                    if 200 <= response.status < 300 and url in _SESSION_PATHS:
                        self._accept_cookie(response)
                    return _Response(response.status, raw)
                except TimeoutError:
                    timed_out = True
                except (OSError, http.client.HTTPException):
                    pass
                finally:
                    if response is not None:
                        response.close()
                    connection.close()
                if timed_out:
                    raise TimeoutError("The Studio request timed out.")
                deadline.remaining()
                raise OSError("The local Studio HTTP request failed.")
        finally:
            self._lock.release()

    def _accept_cookie(self, response: http.client.HTTPResponse) -> None:
        for name, header in response.getheaders():
            if name.lower() != "set-cookie":
                continue
            cookie, *parts = (part.strip() for part in header.split(";"))
            match = re.fullmatch(r"studio_session=([A-Za-z0-9_-]{0,256})", cookie)
            attributes = {}
            for part in parts:
                name, _, value = part.partition("=")
                attributes[name.strip().lower()] = value.strip()
            if (
                match is None
                or "domain" in attributes
                or "secure" in attributes
                or attributes.get("path", "/") != "/"
            ):
                continue
            now = time.time()
            expiration = _expiration(attributes, now)
            token = match[1]
            self._cookie = (token, expiration) if token and expiration > now else None

    def close(self) -> None:
        with self._lock:
            self._closed = True
            self._cookie = None

    def __enter__(self) -> Self:
        return self

    def __exit__(
        self,
        exc_type: type[BaseException] | None,
        exc_value: BaseException | None,
        traceback: TracebackType | None,
    ) -> None:
        self.close()
