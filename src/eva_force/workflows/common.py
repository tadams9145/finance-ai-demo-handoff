"""Shared native tool adapter and protected-transition requests for both graphs."""

from langchain_core.tools import StructuredTool
from langgraph.runtime import Runtime

from eva_force.contracts.operations import CapabilityDenied, Operation, ReadRequest
from eva_force.sdk.client import Capability
from eva_force.sdk.context import WorkerContext
from eva_force.workflows.state import GraphState, GraphUpdate


def read_tool(client: Capability) -> StructuredTool:
    """Bind ephemeral capability outside tool arguments/state; schema forbids extras."""

    def bound_read(operation: Operation, logical_key: str, subject: str | None = None) -> str:
        return client.read(
            ReadRequest(operation=operation, logical_key=logical_key, subject=subject)
        )

    return StructuredTool.from_function(
        func=bound_read,
        name="approved_read",
        description="Request run-bound approved evidence.",
        args_schema=ReadRequest,
    )


def collect(request: ReadRequest, runtime: Runtime[WorkerContext]) -> GraphUpdate:
    receipt = read_tool(runtime.context.client).invoke(
        request.model_dump(), config={"callbacks": []}
    )
    if not isinstance(receipt, str) or not receipt or len(receipt) > 128:
        raise CapabilityDenied("invalid_receipt_reference")
    return {"receipt_ref": receipt, "stage": "evidence_received"}


def trusted_calculate(state: GraphState, runtime: Runtime[WorkerContext]) -> GraphUpdate:
    runtime.context.client.calculate(state["receipt_ref"])
    return {"stage": "calculated"}


def trusted_publish(state: GraphState, runtime: Runtime[WorkerContext]) -> GraphUpdate:
    runtime.context.client.publish()
    return {"stage": "published"}
