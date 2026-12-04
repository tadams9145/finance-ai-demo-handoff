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


MODEL_CONNECTION = "scripted-model"
MODEL_OPERATION = "model.summary.v1"


def is_model_call(operation_id: str | None, connection: str) -> bool:
    """Any operation on the model connection goes to an adapter and never runs as a fixture."""
    return connection == MODEL_CONNECTION


_ADAPTERS: dict[str, type[ModelAdapter]] = {"scripted": ScriptedAdapter, "azure": AzureAdapter}


def from_setting(name: str | None) -> ModelAdapter:
    """Choose the adapter from one deployment setting. A workflow never names a model."""
    try:
        return _ADAPTERS[name or "scripted"]()
    except KeyError:
        raise ValueError("Unknown model adapter setting.") from None
