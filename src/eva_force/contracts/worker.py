"""Small private API envelopes, separate from the public report and review API."""

from typing import Annotated, Literal

from pydantic import AwareDatetime, Field, StrictInt

from eva_force.contracts.operations import ReadRequest
from eva_force.contracts.types import Identifier, Wire, Workflow


class ClaimedAttempt(Wire):
    run_id: Identifier
    workflow: Workflow
    epoch: Annotated[StrictInt, Field(gt=0)]
    expires_at: AwareDatetime


class ReceiptReference(Wire):
    receipt_ref: Identifier


class PrivateReadRequest(ReadRequest):
    # Both fixed graphs have exactly one bound read. No worker-chosen ledger text is needed.
    logical_key: Literal["bound-read"]


class CalculateRequest(Wire):
    receipt_ref: Identifier


class PublishRequest(Wire):
    pass


class OperationAccepted(Wire):
    status: Literal["ok"]
