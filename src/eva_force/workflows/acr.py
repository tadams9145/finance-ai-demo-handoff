"""Saver-free ACR traversal; review is terminal and owned by the trusted API."""

from langgraph.graph import END, START, StateGraph
from langgraph.graph.state import CompiledStateGraph
from langgraph.runtime import Runtime
from langgraph.types import RetryPolicy

from eva_force.sdk.context import WorkerContext
from eva_force.workflows.common import collect, trusted_calculate, trusted_publish
from eva_force.workflows.roles import select_operation
from eva_force.workflows.state import GraphInput, GraphOutput, GraphState, GraphUpdate


def collect_receipt(state: GraphState, runtime: Runtime[WorkerContext]) -> GraphUpdate:
    return collect(select_operation(state), runtime)


def build_acr() -> CompiledStateGraph[GraphState, WorkerContext, GraphInput, GraphOutput]:
    builder = StateGraph(
        GraphState, context_schema=WorkerContext, input_schema=GraphInput, output_schema=GraphOutput
    )
    builder.add_node("collect_receipt", collect_receipt, retry_policy=RetryPolicy(max_attempts=1))
    builder.add_node("analysis", trusted_calculate, retry_policy=RetryPolicy(max_attempts=1))
    builder.add_node(
        "publish_for_review", trusted_publish, retry_policy=RetryPolicy(max_attempts=1)
    )
    # Admission confirms the subject. The conversational projection runs only on an authorized GET.
    builder.add_edge(START, "collect_receipt")
    builder.add_edge("collect_receipt", "analysis")
    builder.add_edge("analysis", "publish_for_review")
    builder.add_edge("publish_for_review", END)
    return builder.compile()
