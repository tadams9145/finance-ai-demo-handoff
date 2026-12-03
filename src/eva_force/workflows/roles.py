"""The fixture NL-to-SQL role selects one release-declared operation."""

from eva_force.contracts.operations import CapabilityDenied, Operation, ReadRequest
from eva_force.sdk.client import LOGICAL_READ_KEY
from eva_force.workflows.state import GraphState


def select_operation(state: GraphState) -> ReadRequest:
    """Deterministic NL-to-SQL role selects an ID; no SQL or source arguments."""
    if state["workflow"] != "acr":
        raise CapabilityDenied("workflow_mismatch")
    return ReadRequest(operation=Operation.ACR_READ, logical_key=LOGICAL_READ_KEY)
