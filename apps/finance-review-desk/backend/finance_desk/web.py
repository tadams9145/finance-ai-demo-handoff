"""Bounded same-origin JSON API and locally authored error messages."""

from eva_workflow_sdk import StudioRequestError
from eva_workflow_sdk.contracts import loads_document
from starlette.datastructures import Headers
from starlette.responses import JSONResponse
from starlette.types import ASGIApp, Message, Receive, Scope, Send

_MAX_BODY = 8192
# Messages and codes come from the desk, including for injected transports.
_STUDIO_ERRORS = {
    "session_expired": (401, "Sign in again with a current fixture code."),
    "fixture_sign_in_denied": (403, "Use a current fixture code from the Studio host."),
    "permission_denied": (403, "Studio denied this action for the current fixture identity."),
    "independent_reviewer": (403, "An independent reviewer must decide this review."),
    "operation_revoked": (403, "A pinned operation was revoked."),
    "unavailable": (404, "The requested record is unavailable."),
    "idempotency_conflict": (409, "This key is already associated with different inputs."),
    "review_expired": (409, "The review packet expired."),
    "review_evidence_stale": (409, "The reviewed evidence is no longer current."),
    "review_conflict": (409, "The current review does not match this decision."),
    "review_not_waiting": (409, "The run is no longer waiting for this review."),
    "review_denied": (409, "Studio denied the review decision."),
    "review_integrity": (409, "The review packet did not pass verification."),
    "release_unavailable": (409, "A pinned operation is unavailable."),
    "queue_full": (409, "The Studio queue reached its limit."),
    "cursor_expired": (410, "Reconcile the event cursor against the current run."),
    "invalid_inputs": (422, "Check the inputs against the pinned release."),
    "invalid_request": (422, "Check field names, value types, and required fields."),
    "invalid_cursor": (422, "The saved event cursor is invalid."),
    "invalid_response": (502, "Studio returned a response the desk could not verify."),
    "timeout": (504, "Studio did not acknowledge the request in time."),
    "request_timeout": (504, "Studio did not acknowledge the request in time."),
}
_OUTCOMES = {"unknown", "read_only", "not_sent", "rejected"}


class DeskError(Exception):
    def __init__(self, status: int, code: str, message: str, outcome: str | None = None):
        super().__init__(message)
        self.status = status
        self.payload = {"code": code, "message": message}
        if outcome is not None:
            self.payload["outcome"] = outcome

    def response(self) -> JSONResponse:
        return JSONResponse({"error": self.payload}, status_code=self.status)


def studio_error(error: StudioRequestError) -> DeskError:
    code = error.code
    if code in _STUDIO_ERRORS:
        status, message = _STUDIO_ERRORS[code]
    else:
        status, code, message = (
            502,
            "studio_unavailable",
            "The Studio request could not be verified.",
        )
    outcome = error.outcome if error.outcome in _OUTCOMES else None
    if outcome == "unknown":
        message += " The write outcome is unknown. Keep the original request key."
    return DeskError(status, code, message, outcome)


class DeskBoundary:
    def __init__(self, app: ASGIApp, *, origin: str | None):
        self.app = app
        self.origin = origin

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        path = scope.get("path", "")
        if scope["type"] != "http" or not (path == "/desk" or path.startswith("/desk/")):
            await self.app(scope, receive, send)
            return

        async def secure(message: Message) -> None:
            if message["type"] == "http.response.start":
                message["headers"] = [
                    *message.get("headers", []),
                    (b"cache-control", b"no-store"),
                    (b"x-content-type-options", b"nosniff"),
                    (b"x-frame-options", b"DENY"),
                    (b"referrer-policy", b"no-referrer"),
                ]
            await send(message)

        try:
            body = await self._read(scope, receive)
        except DeskError as error:
            await error.response()(scope, receive, secure)
            return

        replayed = False

        async def replay() -> Message:
            nonlocal replayed
            if replayed:
                return await receive()
            replayed = True
            return {"type": "http.request", "body": body, "more_body": False}

        await self.app(scope, replay, secure)

    async def _read(self, scope: Scope, receive: Receive) -> bytes:
        headers = Headers(scope=scope)
        here = f"{scope['scheme']}://{headers.get('host', '')}"
        origins = headers.getlist("origin")
        if (
            (self.origin is not None and here != self.origin)
            or (origins and origins != [here])
            or headers.get("sec-fetch-site") in {"cross-site", "same-site"}
        ):
            raise DeskError(403, "origin_denied", "Use the desk from its own local address.")
        body = bytearray()
        while True:
            event = await receive()
            if event["type"] != "http.request":
                raise DeskError(400, "invalid_request", "The request was interrupted.")
            chunk = event.get("body", b"")
            if len(body) + len(chunk) > _MAX_BODY:
                raise DeskError(413, "request_too_large", "The desk request exceeds 8 KiB.")
            body.extend(chunk)
            if not event.get("more_body"):
                break
        if body and headers.get("content-type", "").split(";", 1)[0].strip() != "application/json":
            raise DeskError(415, "invalid_request", "Send the request body as application/json.")
        raw = bytes(body)
        if raw:
            try:
                loads_document(raw, max_bytes=_MAX_BODY)
            except ValueError:
                raise DeskError(422, "invalid_request", "Use an unambiguous JSON object.") from None
        return raw


def unavailable() -> DeskError:
    return DeskError(404, "unavailable", "The requested assessment is unavailable.")


def integrity() -> DeskError:
    return DeskError(
        409, "assessment_integrity", "The Studio record did not match this assessment."
    )
