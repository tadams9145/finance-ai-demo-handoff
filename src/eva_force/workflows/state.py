"""Reference-only channels. Protected facts and credentials have no channel."""

from typing import Literal, NotRequired, TypedDict

from eva_force.contracts.types import Workflow

Stage = Literal[
    "accepted",
    "evidence_received",
    "calculated",
    "published",
]


class GraphInput(TypedDict):
    run_id: str
    workflow: Workflow


class GraphOutput(TypedDict):
    run_id: str
    stage: Stage


class GraphState(GraphInput):
    receipt_ref: NotRequired[str]
    stage: NotRequired[Stage]


class GraphUpdate(TypedDict, total=False):
    receipt_ref: str
    stage: Stage
