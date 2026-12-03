"""Configuration-owned model interface. The local implementation uses synthetic text."""

from collections.abc import Mapping
from dataclasses import dataclass
from typing import Literal, Protocol


@dataclass(frozen=True)
class Reply:
    status: Literal["candidate", "refused", "unavailable"]
    output: Mapping[str, object] | None
    requested_model: str
    served_model: str


class ModelAdapter(Protocol):
    def invoke(self, operation_id: str, inputs: Mapping[str, object]) -> Reply: ...


class ScriptedAdapter:
    def invoke(self, operation_id: str, inputs: Mapping[str, object]) -> Reply:
        if operation_id != "model.summary.v1":
            raise ValueError("Unknown scripted model operation.")
        summary = (
            f"Draft for {inputs['customer_name']}: {inputs['description']} "
            "Confirm the service window with the account team. No external action has been taken."
        )
        return Reply("candidate", {"summary": summary}, "scripted", "scripted")


class AzureAdapter:
    def invoke(self, operation_id: str, inputs: Mapping[str, object]) -> Reply:
        raise NotImplementedError("Azure model adapter is not configured.")
