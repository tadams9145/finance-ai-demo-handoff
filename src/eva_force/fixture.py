"""Explicit, in-process DEMO composition. This module is the local execution entry point."""

from collections.abc import Callable, Iterator, Mapping
from contextlib import contextmanager
from datetime import UTC, date, datetime, timedelta
from pathlib import Path
from typing import Literal

from fastapi.testclient import TestClient
from pydantic import SecretStr

from eva_force.contracts.auth import (
    GATEWAY_AUDIENCE,
    PUBLIC_AUDIENCE,
    WORKER_AUDIENCE,
    CallerIdentity,
    GatewayIdentity,
    TokenClaims,
    WorkerIdentity,
)
from eva_force.contracts.launch import DispatchResult, LaunchRequest
from eva_force.contracts.operations import Profile, SourceRecord
from eva_force.contracts.types import Principal
from eva_force.contracts.worker import ClaimedAttempt
from eva_force.sdk.client import PublicClient, TransportResponse
from eva_force.sdk.worker import WorkerClient
from eva_force.trusted.api import create_app, current_principal
from eva_force.trusted.auth import GATEWAY_HEADER, Authentication
from eva_force.trusted.connectors.fixture import FixtureSource
from eva_force.trusted.dispatch import Dispatcher, InProcessLauncher, Launcher
from eva_force.trusted.runtime import Runtime
from eva_force.trusted.store import Store
from eva_force.trusted.synthetic_auth import SyntheticTokenVerifier
from eva_force.trusted.worker_api import create_worker_app
from eva_force.worker.entry import execute

DEMO_TIME = datetime(2026, 10, 2, 12, tzinfo=UTC)
DEMO_SOURCE_TIME = datetime(2026, 10, 2, 10, tzinfo=UTC)
DEMO_SCOPE = "DEMO-BUSINESS"
DEMO_REPORT = "DEMO-DSR"
REVIEWER = Principal(app="DEMO", user="reviewer-1")
ANALYST = Principal(app="DEMO", user="analyst-1")
FIXTURE_ISSUER = "eva-synthetic"
FIXTURE_GATEWAY = "fixture-gateway"


class InProcessTransport:
    """ASGI transport only. No listeners, redirects, automatic retries or credential discovery."""

    def __init__(self, client: TestClient, headers: Mapping[str, str] | None = None) -> None:
        self._client = client
        self._headers = dict(headers or {})

    def request(
        self,
        method: Literal["GET", "POST"],
        path: str,
        *,
        body: Mapping[str, object] | None,
        headers: Mapping[str, str],
    ) -> TransportResponse:
        if not path.startswith("/") or path.startswith("//"):
            raise ValueError("relative_api_path_required")
        response = self._client.request(
            method, path, json=body, headers={**headers, **self._headers}, follow_redirects=False
        )
        return TransportResponse(response.status_code, response.json())


def demo_profile() -> Profile:
    manifest = Path(__file__).with_name("fixture_data") / "release_profile.json"
    return Profile.model_validate_json(manifest.read_bytes())


def demo_source() -> FixtureSource:
    row = SourceRecord(
        scope=DEMO_SCOPE,
        subject=DEMO_REPORT,
        period=date(2026, 10, 1),
        source_version="v1",
        source_as_of=DEMO_SOURCE_TIME,
        execution_id="template",
        effective_identity="fixture-reader",
        currency="USD",
        row_count=1,
        complete=True,
        truncated=False,
        grain="report-period",
        base_amount="100.00",
    )
    agreements = tuple(
        row.model_copy(
            update={"subject": subject, "grain": "agreement-period", "base_amount": amount}
        )
        for subject, amount in (("A", "12.00"), ("B", "984.25"))
    )
    return FixtureSource((row, *agreements))


class Fixture:
    principal = staticmethod(current_principal)

    def __init__(
        self,
        path: Path,
        *,
        source: FixtureSource | None = None,
        profile: Profile | None = None,
        clock: Callable[[], datetime] = lambda: DEMO_TIME,
    ):
        self.source = source if source is not None else demo_source()
        self.store = Store(path)
        self.runtime = Runtime(self.store, self.source, profile or demo_profile(), clock)
        self.tokens = SyntheticTokenVerifier()
        self.authentication = Authentication(
            self.tokens, issuer=FIXTURE_ISSUER, gateway_id=FIXTURE_GATEWAY, clock=clock
        )
        self.app = create_app(self.runtime, self.authentication)
        self.worker_app = create_worker_app(self.runtime, self.authentication)
        self.dispatcher = Dispatcher(self.runtime, self._execute_launch)

    def public_headers(self, principal: Principal) -> dict[str, str]:
        """Trusted fixture setup only. These credentials confer no stored business grants."""
        now = self.runtime.clock()
        caller = self.tokens.issue(
            TokenClaims(
                issuer=FIXTURE_ISSUER,
                audience=PUBLIC_AUDIENCE,
                not_before=now,
                expires_at=now + timedelta(minutes=5),
                identity=CallerIdentity(principal=principal),
            )
        )
        gateway = self.tokens.issue(
            TokenClaims(
                issuer=FIXTURE_ISSUER,
                audience=GATEWAY_AUDIENCE,
                not_before=now,
                expires_at=now + timedelta(minutes=5),
                identity=GatewayIdentity(gateway_id=FIXTURE_GATEWAY),
            )
        )
        return {
            "Authorization": f"Bearer {caller.get_secret_value()}",
            GATEWAY_HEADER: f"Bearer {gateway.get_secret_value()}",
        }

    @contextmanager
    def public_session(self, principal: Principal) -> Iterator[PublicClient]:
        """Synthetic authenticated SDK session. Credentials never enter public wire models."""
        headers = self.public_headers(principal)

        def revoke() -> None:
            for value in headers.values():
                self.tokens.revoke(SecretStr(value.split(" ", 1)[1]))

        try:
            with TestClient(self.app) as client:
                try:
                    yield PublicClient(InProcessTransport(client, headers))
                finally:
                    revoke()
        finally:
            revoke()

    def worker_credential(self, attempt: ClaimedAttempt) -> SecretStr:
        """Dispatch-side issuance. The credential never gives the worker an issuer handle."""
        return self.tokens.issue(
            TokenClaims(
                issuer=FIXTURE_ISSUER,
                audience=WORKER_AUDIENCE,
                not_before=self.runtime.clock(),
                expires_at=attempt.expires_at,
                identity=WorkerIdentity(
                    run_id=attempt.run_id,
                    epoch=attempt.epoch,
                    actions=("read", "calculate", "publish"),
                ),
            )
        )

    @contextmanager
    def worker_session(self, attempt: ClaimedAttempt) -> Iterator[WorkerClient]:
        credential = self.worker_credential(attempt)
        try:
            with TestClient(self.worker_app) as client:
                try:
                    yield WorkerClient(InProcessTransport(client), attempt.run_id, credential)
                finally:
                    self.tokens.revoke(credential)
        finally:
            # Also cover transport startup failure before entering the worker scope.
            self.tokens.revoke(credential)

    def run_one_pending(self) -> bool:
        """Original direct driver retained for focused runtime tests and existing demos."""
        attempt = self.runtime.claim_attempt()
        if attempt is None:
            return False
        with self.worker_session(attempt) as client:
            execute(attempt.run_id, attempt.workflow, client)
        return True

    def _execute_launch(self, request: LaunchRequest) -> None:
        attempt = ClaimedAttempt(
            run_id=request.run_id,
            workflow=request.workflow,
            epoch=request.epoch,
            expires_at=request.expires_at,
        )
        with self.worker_session(attempt) as client:
            execute(request.run_id, request.workflow, client)

    def dispatch_one(self, launcher: Launcher | None = None) -> DispatchResult:
        return self.dispatcher.dispatch_one(
            launcher if launcher is not None else InProcessLauncher()
        )

    def revoke_viewer(self) -> None:
        self.runtime.revoke(ANALYST, DEMO_SCOPE, DEMO_REPORT, "view")


def demo_fixture(
    path: Path,
    *,
    source: FixtureSource | None = None,
    profile: Profile | None = None,
    clock: Callable[[], datetime] = lambda: DEMO_TIME,
) -> Fixture:
    """Create a fresh fixture. Reopen an existing database with Fixture(path)."""
    path.touch(exist_ok=False)
    fixture = Fixture(path, source=source, profile=profile, clock=clock)
    fixture.runtime.activate(fixture.runtime.profile)
    fixture.runtime.enroll(ANALYST.app)
    for permission in ("start", "view"):
        for subject in (DEMO_REPORT, "A", "B", ""):
            fixture.runtime.grant(ANALYST, DEMO_SCOPE, subject, permission)
    for permission in ("view", "review"):
        fixture.runtime.grant(REVIEWER, DEMO_SCOPE, "A", permission)
    return fixture
