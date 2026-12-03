"""Compile the validated visual definition into native LangGraph nodes and branches."""

from collections.abc import Callable
from dataclasses import dataclass, field
from typing import Protocol, TypedDict

from langgraph.graph import END, START, StateGraph
from langgraph.runtime import Runtime
from langgraph.types import Command, Interrupt, RetryPolicy, interrupt
from langsmith import tracing_context

from . import reviews
from .contracts import Denied, Workflow
from .runtime import Studio


class State(TypedDict):
    run_id: str
    outcome: str


@dataclass(frozen=True)
class Context:
    step: Callable[[str], str] = field(repr=False)
    review: Callable[[str], dict[str, str]] | None = field(default=None, repr=False)
    decide: Callable[[str, object], str] | None = field(default=None, repr=False)


class StepCallable(Protocol):
    def __call__(self, state: State, *, runtime: Runtime[Context]) -> dict[str, str]: ...


def _builder(spec: Workflow, retry_policy: RetryPolicy) -> StateGraph[State, Context, State, State]:
    builder = StateGraph(State, context_schema=Context)
    for node in spec.nodes:

        def build_step(key: str, kind: str) -> StepCallable:
            def call(state: State, *, runtime: Runtime[Context]) -> dict[str, str]:
                if kind == "review":
                    assert runtime.context.review and runtime.context.decide
                    packet = runtime.context.review(key)
                    if "outcome" in packet:
                        return {"outcome": packet["outcome"]}
                    decision = interrupt(packet)
                    return {"outcome": runtime.context.decide(key, decision)}
                return {"outcome": runtime.context.step(key)}

            return call

        builder.add_node(node.id, build_step(node.id, node.kind), retry_policy=retry_policy)
    root = next(n.id for n in spec.nodes if not any(e.target == n.id for e in spec.edges))
    builder.add_edge(START, root)
    for node in spec.nodes:
        edges = [e for e in spec.edges if e.source == node.id]
        if node.kind == "condition":
            builder.add_conditional_edges(
                node.id, lambda state: state["outcome"], {e.port: e.target for e in edges}
            )
        elif node.kind == "review":
            builder.add_conditional_edges(
                node.id,
                lambda state: state["outcome"],
                {"approved": edges[0].target, "rejected": END},
            )
        elif node.kind == "publish":
            builder.add_edge(node.id, END)
        else:
            builder.add_edge(node.id, edges[0].target)
    return builder


def execute(service: Studio, team: str, run_id: str, spec: Workflow) -> None:
    # Legacy synchronous method remains compatible with SDK 0.2 callers.
    def dispatch(node_id: str) -> str:
        return service.step(team, run_id, node_id)

    builder = _builder(spec, RetryPolicy(max_attempts=1))
    with tracing_context(enabled=False):
        builder.compile().invoke(
            {"run_id": run_id, "outcome": "next"},
            config={"recursion_limit": 30, "callbacks": []},
            context=Context(step=dispatch),
        )


def execute_durable(service: Studio, team: str, run_id: str, spec: Workflow, epoch: int) -> bool:
    """Native synchronous checkpoints; committed receipts reconcile a lagging checkpoint."""
    from langchain_core.runnables import RunnableConfig

    from .checkpoints import LocalCheckpoints
    from .runtime import RetryableFixtureError

    def dispatch(node_id: str) -> str:
        return service.step(team, run_id, node_id, epoch=epoch)

    builder = _builder(
        spec,
        RetryPolicy(
            max_attempts=3,
            initial_interval=0.01,
            backoff_factor=2.0,
            jitter=False,
            retry_on=RetryableFixtureError,
        ),
    )
    saver = LocalCheckpoints(service, team, run_id, epoch)
    graph = builder.compile(checkpointer=saver)
    config: RunnableConfig = {
        "configurable": {"thread_id": run_id},
        "recursion_limit": 30,
        "callbacks": [],
    }
    with tracing_context(enabled=False):
        existing = saver.get_tuple(config)
        resume: Command[str] | None = None
        run = service.get("run", run_id, team)
        if run.get("_review_id"):
            saved = reviews.record(service, team, run["_review_id"])
            if saved["decision"] and saved["packet"]["node_id"] not in run["receipts"]:
                reviews.live(service, team, run, saved)
                pending = (
                    [
                        i
                        for _, channel, values in (existing.pending_writes or [])
                        for i in (values if channel == "__interrupt__" else [])
                    ]
                    if existing
                    else []
                )
                if (
                    len(pending) != 1
                    or not isinstance(pending[0], Interrupt)
                    or pending[0].value != {"review_id": run["_review_id"]}
                ):
                    raise Denied(
                        "checkpoint_integrity", "The saved review pause is unavailable.", 409
                    )
                resume = Command(resume={pending[0].id: saved["decision"]["id"]})
        result = graph.invoke(
            resume
            if resume is not None
            else None
            if existing
            else {"run_id": run_id, "outcome": "next"},
            config=config,
            context=Context(
                step=dispatch,
                review=lambda key: reviews.prepare(service, team, run_id, key, epoch),
                decide=lambda key, value: reviews.finish(service, team, run_id, key, epoch, value),
            ),
            durability="sync",
        )
    return bool(result.get("__interrupt__"))
