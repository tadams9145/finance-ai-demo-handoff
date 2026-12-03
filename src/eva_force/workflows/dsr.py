"""Fixed saver-free DSR traversal; the capability enforces protected transitions."""

from langgraph.graph import END, START, StateGraph
from langgraph.graph.state import CompiledStateGraph
from langgraph.runtime import Runtime
from langgraph.types import RetryPolicy

from eva_force.contracts.operations import Operation, ReadRequest
from eva_force.sdk.client import LOGICAL_READ_KEY
from eva_force.sdk.context import WorkerContext
from eva_force.workflows.common import collect, trusted_calculate, trusted_publish
from eva_force.workflows.state import GraphInput, GraphOutput, GraphState, GraphUpdate


def collect_receipt(state: GraphState, runtime: Runtime[WorkerContext]) -> GraphUpdate:
    return collect(ReadRequest(operation=Operation.DSR_READ, logical_key=LOGICAL_READ_KEY), runtime)


def build_dsr() -> CompiledStateGraph[GraphState, WorkerContext, GraphInput, GraphOutput]:
    """Construct explicitly; import never compiles or executes a graph."""
    builder = StateGraph(
        GraphState, context_schema=WorkerContext, input_schema=GraphInput, output_schema=GraphOutput
    )
    builder.add_node("collect_receipt", collect_receipt, retry_policy=RetryPolicy(max_attempts=1))
    builder.add_node(
        "trusted_calculate", trusted_calculate, retry_policy=RetryPolicy(max_attempts=1)
    )
    builder.add_node("trusted_publish", trusted_publish, retry_policy=RetryPolicy(max_attempts=1))
    builder.add_edge(START, "collect_receipt")
    builder.add_edge("collect_receipt", "trusted_calculate")
    builder.add_edge("trusted_calculate", "trusted_publish")
    builder.add_edge("trusted_publish", END)
    return builder.compile()
