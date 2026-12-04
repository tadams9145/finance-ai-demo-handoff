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
class LearnsExamples(Protocol):
    """An adapter that answers from examples, told each one just before it is asked."""

    def learn(self, operation_id: str, example: Mapping[str, object]) -> None: ...


# The one model operation the scripted adapter has a script of its own for.
_SCRIPTED = "model.summary.v1"


class ScriptedAdapter:
    """Answers the built-in summary from its script and any other operation with its example.

    The Studio tells it the example response of the pinned operation before each call, so
    an operation it has never been told about is unavailable rather than guessed.
    """

    def __init__(self) -> None:
        self._examples: dict[str, Mapping[str, object]] = {}

    def learn(self, operation_id: str, example: Mapping[str, object]) -> None:
        self._examples[operation_id] = dict(example)

    def invoke(self, operation_id: str, inputs: Mapping[str, object]) -> Reply:
        if operation_id != _SCRIPTED:
            if operation_id not in self._examples:
                raise ValueError("Unknown scripted model operation.")
            return Reply("candidate", dict(self._examples[operation_id]), "scripted", "scripted")
        summary = (
            f"Draft for {inputs['customer_name']}: {inputs['description']} "
            "Confirm the service window with the account team. No external action has been taken."
        )
        return Reply("candidate", {"summary": summary}, "scripted", "scripted")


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
