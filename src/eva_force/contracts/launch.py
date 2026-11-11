"""Credential-free trusted dispatcher/job-launch envelopes."""

from typing import Literal
from uuid import UUID

from eva_force.contracts.types import SHA256, Identifier, SchemaVersion, Wire
from eva_force.contracts.worker import ClaimedAttempt


class LaunchRequest(ClaimedAttempt):
    schema_version: SchemaVersion = 1
    launch_id: UUID
    release_id: Identifier
    profile_digest: SHA256


class LaunchAcknowledgment(Wire):
    schema_version: SchemaVersion = 1
    launch_id: UUID
    status: Literal["acknowledged", "rejected"]


class DispatchResult(Wire):
    status: Literal["idle", "acknowledged", "rejected", "outcome_unknown", "unavailable"]
    launch: LaunchRequest | None = None


StartOutcome = Literal["executed", "duplicate", "denied", "unavailable"]
