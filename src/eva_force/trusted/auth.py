"""Public gateway/caller and private worker identities have distinct audiences and kinds."""

import re
from collections.abc import Callable, Iterator
from contextlib import ExitStack, contextmanager
from datetime import datetime
from typing import Literal

from pydantic import SecretStr
from starlette.requests import Request

from eva_force.contracts.auth import (
    GATEWAY_AUDIENCE,
    PUBLIC_AUDIENCE,
    WORKER_AUDIENCE,
    CallerIdentity,
    GatewayIdentity,
    InvalidCredential,
    TokenClaims,
    TokenVerifier,
    WorkerAction,
    WorkerIdentity,
)
from eva_force.contracts.types import Principal
from eva_force.trusted.store import EffectGuard

GATEWAY_HEADER = "X-EVA-Gateway-Authorization"
_BEARER = re.compile(r"[A-Za-z0-9._~+/-]+=*")


class AuthenticationFailure(Exception):
    """Only bounded authentication failures may leave a trusted transaction."""

    def __init__(self, status: Literal[401, 403, 503]) -> None:
        self.status = status
        self.code = {
            401: "authentication_required",
            403: "access_denied",
            503: "authentication_unavailable",
        }[status]
        super().__init__(self.code)


def bearer(request: Request, name: str = "Authorization") -> str:
    values = request.headers.getlist(name)
    if len(values) != 1 or len(values[0]) > 4103:
        raise AuthenticationFailure(401)
    scheme, separator, token = values[0].partition(" ")
    if scheme.lower() != "bearer" or not separator or not _BEARER.fullmatch(token):
        raise AuthenticationFailure(401)
    return token


def _close_guard(stack: ExitStack) -> bool:
    try:
        # Never pass transaction exceptions to an adapter: it must not suppress them.
        stack.close()
        return True
    except Exception:
        return False


class Authentication:
    def __init__(
        self,
        verifier: TokenVerifier,
        *,
        issuer: str,
        gateway_id: str,
        clock: Callable[[], datetime],
    ) -> None:
        self.verifier = verifier
        self.issuer = issuer
        self.gateway_id = gateway_id
        self.clock = clock

    def _claims(self, token: str, audience: str) -> TokenClaims:
        claims = None
        unavailable = False
        valid = False
        try:
            verified = self.verifier.verify(token)
            # Revalidate even a constructed model; do not retain sensitive validation context.
            claims = TokenClaims.model_validate_json(verified.model_dump_json(warnings=False))
            now = self.clock()
            valid = (
                claims.issuer == self.issuer
                and claims.audience == audience
                and claims.not_before <= now < claims.expires_at
            )
        except InvalidCredential:
            pass
        except Exception:
            unavailable = True
        if unavailable:
            raise AuthenticationFailure(503)
        if claims is None or not valid:
            raise AuthenticationFailure(401)
        return claims

    def _guard(self, credentials: tuple[tuple[SecretStr, TokenClaims], ...]) -> EffectGuard:
        def validate() -> None:
            for credential, expected in credentials:
                current = self._claims(credential.get_secret_value(), expected.audience)
                if current != expected:
                    raise AuthenticationFailure(401)
            # Public authorization needs caller AND gateway current at the same instant.
            # Verification of the later credential may outlive the earlier one's expiry.
            valid, unavailable = False, False
            try:
                now = self.clock()
                valid = all(
                    expected.not_before <= now < expected.expires_at for _, expected in credentials
                )
            except Exception:
                unavailable = True
            if unavailable:
                raise AuthenticationFailure(503)
            if not valid:
                raise AuthenticationFailure(401)

        @contextmanager
        def hold() -> Iterator[Callable[[], None]]:
            stack = ExitStack()
            available = False
            try:
                stack.enter_context(self.verifier.hold())
                available = True
            except Exception:
                _close_guard(stack)
            if not available:
                raise AuthenticationFailure(503)
            failed = True
            try:
                validate()
                yield validate
                failed = False
            finally:
                # Preserve an existing authorization/effect failure. A cleanup failure
                # after commit is a bounded unavailable reply, never a false success or
                # permission for implicit retry; the durable ledger determines outcome.
                if not _close_guard(stack) and not failed:
                    raise AuthenticationFailure(503)

        return hold

    def public_principal(self, request: Request) -> Principal:
        gateway_token = SecretStr(bearer(request, GATEWAY_HEADER))
        gateway_claims = self._claims(gateway_token.get_secret_value(), GATEWAY_AUDIENCE)
        gateway = gateway_claims.identity
        if not isinstance(gateway, GatewayIdentity) or gateway.gateway_id != self.gateway_id:
            raise AuthenticationFailure(401)
        caller_token = SecretStr(bearer(request))
        caller_claims = self._claims(caller_token.get_secret_value(), PUBLIC_AUDIENCE)
        caller = caller_claims.identity
        if not isinstance(caller, CallerIdentity):
            raise AuthenticationFailure(401)
        request.state.effect_guard = self._guard(
            ((gateway_token, gateway_claims), (caller_token, caller_claims))
        )
        return caller.principal

    def worker_identity(
        self, request: Request, run_id: str, action: WorkerAction
    ) -> WorkerIdentity:
        token = SecretStr(bearer(request))
        claims = self._claims(token.get_secret_value(), WORKER_AUDIENCE)
        identity = claims.identity
        if not isinstance(identity, WorkerIdentity):
            raise AuthenticationFailure(401)
        if identity.run_id != run_id or action not in identity.actions:
            # A rejected credential must not inspect or change another run.
            raise AuthenticationFailure(403)
        request.state.effect_guard = self._guard(((token, claims),))
        return identity
