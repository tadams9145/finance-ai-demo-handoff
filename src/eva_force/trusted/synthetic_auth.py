"""Session-local opaque credentials for offline exercises. No Entra or JWT integration."""

from collections.abc import Iterator
from contextlib import contextmanager
from hashlib import sha256
from secrets import token_urlsafe
from threading import RLock

from pydantic import SecretStr

from eva_force.contracts.auth import InvalidCredential, TokenClaims


class SyntheticTokenVerifier:
    """Only fixture composition can issue credentials. No issuance HTTP endpoint exists.

    Keep digests rather than bearer strings in the registry. Reopening a fixture creates a
    fresh registry. Persisted run leases and grants remain authoritative across that restart.
    """

    def __init__(self) -> None:
        self._credentials: dict[str, TokenClaims] = {}
        self._lock = RLock()

    @contextmanager
    def hold(self) -> Iterator[None]:
        with self._lock:
            yield

    def issue(self, claims: TokenClaims) -> SecretStr:
        claims = TokenClaims.model_validate_json(claims.model_dump_json())
        token = token_urlsafe(32)
        with self._lock:
            self._credentials[sha256(token.encode()).hexdigest()] = claims
        return SecretStr(token)

    def revoke(self, token: SecretStr) -> None:
        with self._lock:
            self._credentials.pop(sha256(token.get_secret_value().encode()).hexdigest(), None)

    def verify(self, token: str) -> TokenClaims:
        with self._lock:
            claims = self._credentials.get(sha256(token.encode()).hexdigest())
        if claims is None:
            raise InvalidCredential("invalid_credential")
        return claims
