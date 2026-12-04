"""Configuration-owned model interface. The local implementation uses synthetic text."""

from collections.abc import Mapping
from dataclasses import dataclass
from typing import Literal, Protocol, runtime_checkable


@dataclass(frozen=True)
class Reply:
    status: Literal["candidate", "refused", "unavailable"]
    output: Mapping[str, object] | None
    requested_model: str
    served_model: str


class ModelAdapter(Protocol):
    def invoke(self, operation_id: str, inputs: Mapping[str, object]) -> Reply: ...


@runtime_checkable
class AnswersFromExamples(Protocol):
    """An adapter that answers from the example response of the pinned operation.

    The example travels with each call, so nothing is stored between calls and two calls,
    from two workspaces that approved different examples under one ID, cannot cross.
    """

    def answer(
        self, operation_id: str, inputs: Mapping[str, object], example: Mapping[str, object]
    ) -> Reply: ...


# The one model operation the scripted adapter has a script of its own for.
_SCRIPTED = "model.summary.v1"


class ScriptedAdapter:
    """Answers the built-in summary from its script and any other operation with its example."""

    def invoke(self, operation_id: str, inputs: Mapping[str, object]) -> Reply:
        if operation_id != _SCRIPTED:
            raise ValueError("Unknown scripted model operation.")
        summary = (
            f"Draft for {inputs['customer_name']}: {inputs['description']} "
            "Confirm the service window with the account team. No external action has been taken."
        )
        return Reply("candidate", {"summary": summary}, "scripted", "scripted")

    def answer(
        self, operation_id: str, inputs: Mapping[str, object], example: Mapping[str, object]
    ) -> Reply:
        """The Studio's path: an operation with no script returns the example it carries."""
        if operation_id == _SCRIPTED:
            return self.invoke(operation_id, inputs)
        return Reply("candidate", dict(example), "scripted", "scripted")


class AzureAdapter:
    def invoke(self, operation_id: str, inputs: Mapping[str, object]) -> Reply:
        raise NotImplementedError("Azure model adapter is not configured.")


MODEL_CONNECTION = "scripted-model"


def is_model_call(operation_id: str | None, connection: str) -> bool:
    """Every operation on the model connection reaches the adapter, and no other does.

    Pass the connection the pinned release records for the step, never one read from an
    object that could have been changed after the release was frozen.
    """
    return operation_id is not None and connection == MODEL_CONNECTION


_ADAPTERS: dict[str, type[ModelAdapter]] = {"scripted": ScriptedAdapter, "azure": AzureAdapter}


def from_setting(name: str | None) -> ModelAdapter:
    """Choose the adapter from one deployment setting. A workflow never names a model."""
    try:
        return _ADAPTERS[name or "scripted"]()
    except KeyError:
        raise ValueError("Unknown model adapter setting.") from None
