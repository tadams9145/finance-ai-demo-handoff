"""The certified workflow types this Studio offers, and what each needs beyond its definition.

A pack pairs a certified type with the parts it uses, its starting example cases, the form a
requester or an example case fills in, and the values of a review packet that a case may
assert on. Every module in `studio_lab.packs` that defines `PACK` is offered, so adding a
type adds a module and changes no other.

An analyst may build only certified types. Any other workflow is uncertified and needs the
separate right to author one.
"""

from collections.abc import Callable, Mapping
from dataclasses import dataclass
from functools import cache
from importlib import import_module
from pkgutil import iter_modules
from typing import TYPE_CHECKING, Annotated, Any, Literal

from eva_workflow_sdk.certified_types import CertifiedType, applicable
from eva_workflow_sdk.origins import classify_origin
from pydantic import Field

from .contracts import Name, Operation, Wire, Workflow

if TYPE_CHECKING:
    from .runtime import Studio

Label = Annotated[str, Field(min_length=1, max_length=40)]


class Choice(Wire):
    value: Annotated[str, Field(min_length=1, max_length=80)]
    label: Label


class FormField(Wire):
    """One value a requester, or the author of an example case, fills in."""

    name: Name
    label: Label
    kind: Literal["text", "decimal", "choice"]
    default: Annotated[str, Field(max_length=80)]
    choices: Annotated[list[Choice], Field(max_length=12)] = Field(default_factory=list)


class ObservedField(Wire):
    """A value in the review packet that an example case may state an expectation for."""

    name: Name
    label: Label
    path: Annotated[list[Name], Field(min_length=1, max_length=4)]
    choices: Annotated[list[Choice], Field(max_length=12)] = Field(default_factory=list)


class ExampleCase(Wire):
    """A made-up request, the reviewer's action, and what the workflow should then do."""

    name: Name
    inputs: dict[str, Any]
    action: Literal["approve", "reject"]
    expected_outcome: Literal["approved", "returned"]
    expected: dict[Name, str] = Field(default_factory=dict, max_length=8)


def _unchanged(inputs: dict[str, Any], now: str) -> dict[str, Any]:
    return inputs


def _nothing(service: "Studio", team: str, actor: str, inputs: dict[str, Any]) -> None:
    return None


@dataclass(frozen=True)
class TypePack:
    descriptor: CertifiedType
    operations: Callable[[], list[Operation]]
    example_cases: Callable[[], list[ExampleCase]]
    form: tuple[FormField, ...]
    observed: tuple[ObservedField, ...]
    # Turn filled-in form values into the workflow's inputs at the given moment.
    build_input: Callable[[Mapping[str, str], str], dict[str, Any]]
    # Re-stamp time-sensitive inputs so a stored example can be rehearsed later.
    refresh_input: Callable[[dict[str, Any], str], dict[str, Any]] = _unchanged
    # Whatever the type's own domain needs in place before these inputs are submitted.
    before_submit: Callable[["Studio", str, str, dict[str, Any]], None] = _nothing

    def observe(self, fields: Mapping[str, Any]) -> dict[str, str | None]:
        """Read each observed value from a review packet's fields; absent values are None."""
        seen: dict[str, str | None] = {}
        for item in self.observed:
            value: Any = fields
            for part in item.path:
                value = value.get(part) if isinstance(value, Mapping) else None
            seen[item.name] = value if isinstance(value, str) else None
        return seen


def _check(pack: TypePack) -> None:
    """Refuse a pack whose parts do not match its type, above all an unmarked AI operation."""
    kind = pack.descriptor
    parts = {operation.id: operation for operation in pack.operations()}
    roles = [role for role in kind.roles if role.kind == "operation"]
    if set(parts) != {role.operation for role in roles}:
        raise ValueError(f"The {kind.id} pack must supply exactly the operations its type uses.")
    for role in roles:
        drafts = classify_origin(parts[role.operation or ""].connection) == "ai_draft"
        if drafts != role.ai_draft:
            raise ValueError(f"The {kind.id} type must mark exactly its AI operations as drafts.")
    observed = {item.name for item in pack.observed}
    fields = {field.name for field in kind.variants[0].inputs}
    for case in pack.example_cases():
        if not set(case.expected) <= observed or set(case.inputs) - fields:
            raise ValueError(f"The {kind.id} pack's example cases do not fit its type.")


@cache
def packs() -> tuple[TypePack, ...]:
    from . import packs as package

    found = []
    for module in sorted(iter_modules(package.__path__), key=lambda item: item.name):
        pack = getattr(import_module(f"{package.__name__}.{module.name}"), "PACK", None)
        if isinstance(pack, TypePack):
            found.append(pack)
    for pack in found:
        _check(pack)
    ids = [pack.descriptor.id for pack in found]
    reserved = [pack.descriptor.workflow_id for pack in found if pack.descriptor.workflow_id]
    if len(set(ids)) != len(ids) or len(set(reserved)) != len(reserved):
        raise ValueError("Certified types need distinct IDs and distinct reserved workflow IDs.")
    return tuple(found)


def get(type_id: str) -> TypePack:
    """Return the pack for a certified type ID; raise KeyError for an unknown one."""
    for pack in packs():
        if pack.descriptor.id == type_id:
            return pack
    raise KeyError(type_id)


def for_workflow(spec: Workflow) -> TypePack | None:
    """Return the pack of the certified type a workflow belongs to, or None.

    A workflow that names a certified type this Studio does not offer raises
    `certified_types.TypeUnavailable`; it is never treated as uncertified.
    """
    available = packs()
    kind = applicable(spec, [pack.descriptor for pack in available])
    return next((pack for pack in available if pack.descriptor is kind), None)


def certified_type_of(spec: Workflow) -> str | None:
    """Return the ID of the certified type this workflow belongs to, or None."""
    pack = for_workflow(spec)
    return None if pack is None else pack.descriptor.id
