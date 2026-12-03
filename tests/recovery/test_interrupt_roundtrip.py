"""T04 isolated native compatibility probe; no production saver or review authority."""

import pickle
from dataclasses import dataclass, field
from typing import TypedDict

import pytest
from langgraph.checkpoint.memory import InMemorySaver
from langgraph.checkpoint.serde.jsonplus import JsonPlusSerializer
from langgraph.graph import END, START, StateGraph
from langgraph.runtime import Runtime
from langgraph.types import Command, Interrupt, interrupt
from langsmith import tracing_context


class ProbeState(TypedDict, total=False):
    packet_ref: str
    decision_ref: str


@dataclass(frozen=True)
class ProbeContext:
    marker: str = field(repr=False)


def test_native_interrupt_serde_roundtrip_isolated(forbid_network):
    serde = JsonPlusSerializer(
        pickle_fallback=False,
        allowed_json_modules=[],
        allowed_msgpack_modules=[("langgraph.types", "Interrupt")],
    )
    saver = InMemorySaver(serde=serde)
    seen = []

    def pause(state: ProbeState, runtime: Runtime[ProbeContext]):
        seen.append(runtime.context.marker)
        decision_ref = interrupt({"packet_ref": state["packet_ref"]})
        if not isinstance(decision_ref, str) or decision_ref != "decision-opaque":
            raise ValueError("untrusted_decision_reference")
        # This is a compatibility marker only, never an approval transition.
        return {"decision_ref": decision_ref}

    graph = (
        StateGraph(ProbeState, context_schema=ProbeContext)
        .add_node("pause", pause)
        .add_edge(START, "pause")
        .add_edge("pause", END)
        .compile(checkpointer=saver)
    )
    config = {"configurable": {"thread_id": "synthetic-probe"}, "callbacks": []}
    with tracing_context(enabled=False):
        paused = graph.invoke(
            {"packet_ref": "packet-opaque"},
            config,
            context=ProbeContext("SECRET-OLD-CONTEXT"),
            durability="sync",
        )
        assert paused["__interrupt__"][0].value == {"packet_ref": "packet-opaque"}
        native_interrupt = paused["__interrupt__"][0]
        assert isinstance(native_interrupt, Interrupt)
        assert serde.loads_typed(serde.dumps_typed(native_interrupt)) == native_interrupt
        before = saver.get_tuple(config)
        assert before is not None and before.parent_config is not None
        assert before.checkpoint["channel_versions"]
        assert any(channel == "__interrupt__" for _, channel, _ in before.pending_writes)
        history = list(saver.list(config))
        assert history
        assert all("SECRET" not in repr(checkpoint) for checkpoint in history)

        # Native saver stores encoded blobs/pending writes, not just public graph output.
        encoded = repr((saver.storage, saver.writes, saver.blobs))
        assert "SECRET" not in encoded
        resumed = graph.invoke(
            Command(resume="decision-opaque"),
            config,
            context=ProbeContext("SECRET-FRESH-CONTEXT"),
            durability="sync",
        )
        assert resumed["decision_ref"] == "decision-opaque"
        assert seen == ["SECRET-OLD-CONTEXT", "SECRET-FRESH-CONTEXT"]
        assert "__interrupt__" not in resumed
        assert saver.get_tuple({"configurable": {"thread_id": "other-thread"}}) is None
    with pytest.raises(NotImplementedError):
        serde.loads_typed(("pickle", pickle.dumps({"not": "accepted"})))
    assert forbid_network == []


@pytest.mark.asyncio
async def test_async_native_saver_surface_and_fresh_context(forbid_network):
    saver = InMemorySaver(
        serde=JsonPlusSerializer(
            pickle_fallback=False,
            allowed_json_modules=[],
            allowed_msgpack_modules=[("langgraph.types", "Interrupt")],
        )
    )
    contexts = []

    async def pause(state: ProbeState, runtime: Runtime[ProbeContext]):
        contexts.append(runtime.context.marker)
        reference = interrupt({"packet_ref": state["packet_ref"]})
        assert reference == "decision-opaque"
        return {"decision_ref": reference}

    graph = (
        StateGraph(ProbeState, context_schema=ProbeContext)
        .add_node("pause", pause)
        .add_edge(START, "pause")
        .add_edge("pause", END)
        .compile(checkpointer=saver)
    )
    config = {"configurable": {"thread_id": "async-synthetic-probe"}, "callbacks": []}
    with tracing_context(enabled=False):
        paused = await graph.ainvoke(
            {"packet_ref": "packet-opaque"},
            config,
            context=ProbeContext("SECRET-ASYNC-OLD"),
            durability="sync",
        )
        assert paused["__interrupt__"]
        checkpoint = await saver.aget_tuple(config)
        assert checkpoint.parent_config is not None
        assert any(channel == "__interrupt__" for _, channel, _ in checkpoint.pending_writes)
        history = [row async for row in saver.alist(config, limit=2)]
        assert len(history) == 2
        assert "SECRET" not in repr(history)
        resumed = await graph.ainvoke(
            Command(resume="decision-opaque"),
            config,
            context=ProbeContext("SECRET-ASYNC-FRESH"),
            durability="sync",
        )
        assert resumed["decision_ref"] == "decision-opaque"
        assert contexts == ["SECRET-ASYNC-OLD", "SECRET-ASYNC-FRESH"]
        assert "SECRET" not in repr((saver.storage, saver.writes, saver.blobs))
    assert forbid_network == []


def test_serializer_does_not_reconstruct_unlisted_classes():
    constructed = []

    @dataclass
    class Unlisted:
        reference: str

        def __post_init__(self):
            constructed.append(self.reference)

    serde = JsonPlusSerializer(
        pickle_fallback=False,
        allowed_json_modules=[],
        allowed_msgpack_modules=[],
    )
    encoded = serde.dumps_typed(Unlisted("synthetic-reference"))
    decoded = serde.loads_typed(encoded)
    assert constructed == ["synthetic-reference"]
    # Native serde degrades unknown classes to primitive maps. A future trusted
    # checkpoint ingress must validate the exact safe wire schema before storage;
    # this compatibility probe does not qualify arbitrary deserialized objects.
    assert not isinstance(decoded, Unlisted)
    assert decoded == {"reference": "synthetic-reference"}
