"""Ephemeral context injected through native LangGraph runtime context."""

from dataclasses import dataclass, field

from eva_force.sdk.client import Capability


@dataclass(frozen=True, slots=True)
class WorkerContext:
    client: Capability = field(repr=False)
