"""Explicit, bounded dispatch with no imports of trusted storage or policy."""

from langsmith import tracing_context

from eva_force.contracts.operations import CapabilityDenied
from eva_force.contracts.types import Workflow
from eva_force.sdk.client import Capability
from eva_force.sdk.context import WorkerContext
from eva_force.workflows.acr import build_acr
from eva_force.workflows.dsr import build_dsr


def execute(run_id: str, workflow: Workflow, client: Capability) -> None:
    """Run one claimed attempt. The trusted client records safe denial outcomes."""
    # The inner scope is necessary even under an offline evaluation runner.
    with tracing_context(enabled=False):
        graph = build_dsr() if workflow == "dsr" else build_acr()
        try:
            graph.invoke(
                {"run_id": run_id, "workflow": workflow},
                config={"recursion_limit": 8, "callbacks": []},
                context=WorkerContext(client=client),
            )
        except CapabilityDenied:
            # The runtime has already recorded the protected reason/outcome.
            return
