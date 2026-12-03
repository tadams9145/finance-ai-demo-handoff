"""Verified identity contracts. Tokens are transport credentials, never workflow input."""

from contextlib import AbstractContextManager
from typing import Annotated, Literal, Protocol

from pydantic import AwareDatetime, Field, StrictInt

from eva_force.contracts.types import Identifier, Principal, Wire

PUBLIC_AUDIENCE = "eva-public"
GATEWAY_AUDIENCE = "eva-gateway"
WORKER_AUDIENCE = "eva-worker"
WorkerAction = Literal["read", "calculate", "publish"]


class CallerIdentity(Wire):
    kind: Literal["caller"] = "caller"
    principal: Principal


class GatewayIdentity(Wire):
    kind: Literal["gateway"] = "gateway"
    gateway_id: Identifier


class WorkerIdentity(Wire):
    kind: Literal["worker"] = "worker"
    run_id: Identifier
    epoch: Annotated[StrictInt, Field(gt=0)]
    actions: tuple[WorkerAction, ...]


Identity = Annotated[CallerIdentity | GatewayIdentity | WorkerIdentity, Field(discriminator="kind")]


class TokenClaims(Wire):
    issuer: Identifier
    audience: Identifier
    not_before: AwareDatetime
    expires_at: AwareDatetime
    identity: Identity


class InvalidCredential(Exception):
    """Verifier rejection. Never put a token or provider response in this exception."""


class TokenVerifier(Protocol):
    def hold(self) -> AbstractContextManager[None]:
        """Serialize credential revocation with a short trusted state transaction.

        verify() must remain callable inside this context. Never hold it over source I/O.
        Exit must release the lock without failing; it receives no transaction exceptions.
        Connected adapters must qualify this ordering separately; verification alone is
        insufficient for the local effect-boundary contract.
        """
        ...

    def verify(self, token: str) -> TokenClaims:
        """Authenticate the credential before returning claims, or raise InvalidCredential.

        The API additionally enforces issuer, audience, time and identity kind. A connected
        verifier and its gateway trust binding require separate qualification.
        """
        ...
