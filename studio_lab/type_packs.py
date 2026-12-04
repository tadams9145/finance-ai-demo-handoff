"""The certified workflow types this Studio offers, and what each needs beyond its definition.

A pack pairs a certified type with the operations and rules it uses, its starting example
cases, the form a requester or an example case fills in, and the values of a review packet
that a case may assert on. Every module in `studio_lab.packs` must define `PACK`; adding a
type adds a module and changes no other. A pack that does not fit its own type is refused
when the packs are loaded, so a type an analyst can choose can always complete its examples.

An analyst may build only certified types. Any other workflow is uncertified and needs the
separate right to author one.
"""

from collections.abc import Callable, Mapping
from dataclasses import dataclass
from functools import cache
from importlib import import_module
from pkgutil import iter_modules
from typing import TYPE_CHECKING, Annotated, Any, Literal

from eva_workflow_sdk.certified_types import (
    CertifiedType,
    applicable,
    builtin,
    check_parts,
    structure,
)
from eva_workflow_sdk.contracts import TypePin
from eva_workflow_sdk.logic_contract import FrozenLogic
from eva_workflow_sdk.validation import validate_graph
from pydantic import Field, model_validator

from .contracts import Denied, Name, Operation, Wire, Workflow, check_payload, digest

if TYPE_CHECKING:
    from .runtime import Studio

Label = Annotated[str, Field(min_length=1, max_length=40)]
# Any moment will do for checking that a pack's own examples build valid requests.
_CHECKED_AT = "2026-01-01T00:00:00+00:00"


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
    """A made-up request, the reviewer's action, and what the workflow should then do.

    A case normally keeps form values, so it can be edited later and its request is built
    fresh each time it is rehearsed. A case written as a complete request keeps that
    request instead, and is re-stamped for rehearsal by the pack's `refresh_input`.
    """

    name: Name
    form: Annotated[dict[Name, str], Field(max_length=12)] | None = None
    inputs: dict[str, Any] | None = None
    action: Literal["approve", "reject"]
    expected_outcome: Literal["approved", "returned"]
    expected: Annotated[dict[Name, str], Field(max_length=8)] = Field(default_factory=dict)

    @model_validator(mode="after")
    def one_request(self) -> "ExampleCase":
        if (self.form is None) == (self.inputs is None):
            raise ValueError("A case keeps form values or a complete request, never both.")
        return self


def _unchanged(inputs: dict[str, Any], now: str) -> dict[str, Any]:
    return inputs


def _nothing(service: "Studio", team: str, actor: str, inputs: dict[str, Any]) -> None:
    return None


def _anyone(service: "Studio", team: str, actor: str, permission: str) -> None:
    return None


@dataclass(frozen=True)
class TypePack:
    descriptor: CertifiedType
    operations: tuple[Operation, ...]
    cases: tuple[ExampleCase, ...]
    form: tuple[FormField, ...]
    observed: tuple[ObservedField, ...]
    # Turn complete form values into the workflow's inputs at the given moment. Raise
    # ValueError for a value the form does not allow. Called once for each request; a
    # retry of the request reuses the inputs built the first time.
    build_input: Callable[[Mapping[str, str], str], dict[str, Any]]
    # The rule versions the type ships, each to be approved by a second person before use.
    rules: tuple[FrozenLogic, ...] = ()
    # Recover form values from inputs built earlier, for a type that has stored requests.
    read_form: Callable[[dict[str, Any]], dict[str, str]] | None = None
    # Re-stamp time-sensitive inputs so a stored scenario can be rehearsed later.
    refresh_input: Callable[[dict[str, Any], str], dict[str, Any]] = _unchanged
    # Whatever the type's own domain needs in place before new inputs are first submitted.
    before_submit: Callable[["Studio", str, str, dict[str, Any]], None] = _nothing
    # Refuse a person the type's own domain does not entitle to this permission.
    authorize: Callable[["Studio", str, str, str], None] = _anyone
    # What a reviewer or reader needs beyond the general rights, said in plain words.
    access_notes: tuple[str, ...] = ()

    def observe(self, fields: Mapping[str, Any]) -> dict[str, str | None]:
        """Read each observed value from a review packet's fields; absent values are None."""
        seen: dict[str, str | None] = {}
        for item in self.observed:
            value: Any = fields
            for part in item.path:
                value = value.get(part) if isinstance(value, Mapping) else None
            seen[item.name] = value if isinstance(value, str) else None
        return seen


def _unique(values: list[Any]) -> bool:
    return len(set(values)) == len(values)


def form_values(pack: TypePack, form: Mapping[str, str]) -> dict[str, str]:
    """Complete form values with the form's defaults, refusing what the form does not allow."""
    fields = {field.name: field for field in pack.form}
    if not set(form) <= set(fields):
        raise ValueError("The form has no such field.")
    values = {name: form.get(name, field.default) for name, field in fields.items()}
    for name, value in values.items():
        if fields[name].kind == "choice" and value not in {c.value for c in fields[name].choices}:
            raise ValueError("The form does not offer that choice.")
    return values


def build(pack: TypePack, case: ExampleCase, now: str) -> dict[str, Any]:
    """The request a case stands for at the given moment; raise ValueError if it has none."""
    if case.inputs is not None:
        return pack.refresh_input(case.inputs, now)
    return pack.build_input(form_values(pack, case.form or {}), now)


def check(pack: TypePack) -> None:
    """Refuse a pack whose operations, rules, form or cases do not fit its type."""
    kind = pack.descriptor
    try:
        # A copy made with changed fields skips validation; what is shipped must still hold.
        for item in (*pack.operations, *pack.rules, *pack.cases, *pack.form, *pack.observed):
            type(item).model_validate(item.model_dump(mode="json"))
    except ValueError:
        raise ValueError(
            f"The {kind.id} pack ships an operation, rule or case that is not valid."
        ) from None
    parts = {operation.id: operation for operation in pack.operations}
    used = {role.operation for role in kind.roles if role.kind == "operation"}
    pinned_rules = {
        (node.logic.id, node.logic.version, node.logic.digest)
        for variant in kind.templates()
        for node in variant.nodes
        if node.logic is not None
    }
    if len(parts) != len(pack.operations) or set(parts) != used:
        raise ValueError(f"The {kind.id} pack must supply exactly the operations its type uses.")
    shipped = [(rule.id, rule.version, rule.digest) for rule in pack.rules]
    if not _unique(shipped) or set(shipped) != pinned_rules:
        raise ValueError(f"The {kind.id} pack must supply exactly the rule versions its type pins.")
    if check_parts(kind, parts):
        raise ValueError(f"The {kind.id} type must mark exactly its AI operations as drafts.")
    for variant in kind.templates():
        present = {node.operation for node in variant.nodes if node.operation}
        catalog = {name: parts[name] for name in present}
        # Judged by this pack's own definition, never by a shipped copy of the same type.
        if (
            validate_graph(variant, catalog)
            or structure(variant, kind)
            or check_parts(kind, catalog)
        ):
            raise ValueError(f"A variant of the {kind.id} type is not valid for its operations.")
    observed = {item.name: item for item in pack.observed}
    if not _unique([field.name for field in pack.form]) or len(observed) != len(pack.observed):
        raise ValueError(f"The {kind.id} pack repeats a form field or an observed value.")
    if not _unique([case.name for case in pack.cases]) or not 3 <= len(pack.cases) <= 12:
        raise ValueError(f"The {kind.id} pack needs three to twelve differently named cases.")
    agrees = {"approve": "approved", "reject": "returned"}
    if any(agrees[case.action] != case.expected_outcome for case in pack.cases):
        raise ValueError(f"The {kind.id} pack has a case whose outcome its action cannot give.")
    if {case.expected_outcome for case in pack.cases} != {"approved", "returned"}:
        # The starting cases must be able to pass the gate: one approved, one returned.
        raise ValueError(f"The {kind.id} pack needs a case that is approved and one returned.")
    for case in pack.cases:
        try:
            for name, value in case.expected.items():
                choices = {choice.value for choice in observed[name].choices}
                if choices and value not in choices:
                    raise ValueError("A case expects a value the workflow cannot report.")
            check_payload(list(kind.templates()[0].inputs), build(pack, case, _CHECKED_AT))
        except (ValueError, KeyError, TypeError):
            raise ValueError(f"The {kind.id} pack's example cases do not fit its type.") from None


@cache
def _registry() -> tuple[tuple[TypePack, ...], dict[TypePin, TypePack]]:
    from . import packs as package

    found = []
    for module in sorted(iter_modules(package.__path__), key=lambda item: item.name):
        pack = getattr(import_module(f"{package.__name__}.{module.name}"), "PACK", None)
        if not isinstance(pack, TypePack):
            raise ValueError(f"The module packs.{module.name} must define PACK as a type pack.")
        check(pack)
        found.append(pack)
    ids = [pack.descriptor.id for pack in found]
    reserved = [pack.descriptor.workflow_id for pack in found if pack.descriptor.workflow_id]
    if not _unique(ids) or not _unique(reserved):
        raise ValueError("Certified types need distinct IDs and distinct reserved workflow IDs.")
    shipped = {kind.workflow_id: kind.pin() for kind in builtin()}
    for pack in found:
        kind = pack.descriptor
        if kind.workflow_id is not None and shipped.get(kind.workflow_id) != kind.pin():
            raise ValueError(
                f"The {kind.id} type differs from the copy the SDK ships, so run "
                "scripts/build_certified_types.py to regenerate that copy."
            )
    documents: dict[Any, str] = {}
    for pack in found:
        for operation in pack.operations:
            if documents.setdefault(operation.id, digest(operation)) != digest(operation):
                raise ValueError("Two certified types define the same operation differently.")
        for rule in pack.rules:
            if documents.setdefault((rule.id, rule.version), rule.digest) != rule.digest:
                raise ValueError("Two certified types define the same rule version differently.")
    return tuple(found), {pack.descriptor.pin(): pack for pack in found}


def packs() -> tuple[TypePack, ...]:
    """Every certified type this Studio offers, each checked against its own definition."""
    return _registry()[0]


def get(type_id: str) -> TypePack:
    """Return the pack for a certified type ID; raise KeyError for an unknown one."""
    for pack in packs():
        if pack.descriptor.id == type_id:
            return pack
    raise KeyError(type_id)


def pinned(pin: TypePin) -> TypePack | None:
    """Return the offered pack with exactly this pin, or None."""
    return _registry()[1].get(pin)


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


def install(service: "Studio", team: str, pack: TypePack, *, author: str, approver: str) -> None:
    """Register and approve a pack's operations and rule versions, as two different people.

    All or nothing: the owner lock is held throughout, and if any step is refused every row
    the install wrote is put back as it was, in one transaction, before the refusal is
    raised. Each step opens its own transaction, so they cannot share one.
    """
    if author == approver:
        raise Denied(
            "independent_approver_required",
            "A second person must approve the parts of a certified type.",
            403,
        )
    with service.lock:
        before = _rows(service, team)
        try:
            _install(service, team, pack, author=author, approver=approver)
        except BaseException:
            _put_back(service, team, before)
            raise


def _rows(service: "Studio", team: str) -> dict[tuple[str, str], tuple[str, str]]:
    query = "SELECT kind, id, body, digest FROM documents WHERE team = ?"
    return {(kind, key): (body, mac) for kind, key, body, mac in service.db.execute(query, (team,))}


def _put_back(service: "Studio", team: str, before: dict[tuple[str, str], tuple[str, str]]) -> None:
    from . import finance

    with finance.transaction(service):
        for kind, key in set(_rows(service, team)) - set(before):
            service.db.execute(
                "DELETE FROM documents WHERE kind = ? AND id = ? AND team = ?", (kind, key, team)
            )
        for (kind, key), (body, mac) in before.items():
            service.db.execute(
                "INSERT INTO documents VALUES(?,?,?,?,?) ON CONFLICT(kind,id,team) "
                "DO UPDATE SET body=excluded.body,digest=excluded.digest",
                (kind, key, team, body, mac),
            )


def _install(service: "Studio", team: str, pack: TypePack, *, author: str, approver: str) -> None:
    from . import custom_logic

    for operation in pack.operations:
        record = service.get("operation", operation.id, team, required=False)
        if record is None:
            service.register(team, operation, actor=author)
        elif digest(record["operation"]) != digest(operation):
            raise Denied("operation_exists", "The workspace contains a different operation.", 409)
        ownership = service.get("operation_governance", operation.id, team)
        if (
            record is None
            or record["status"] != "approved"
            or ownership.get("approved_by") != approver
        ):
            service.approve(team, operation.id, actor=approver)
    for rule in pack.rules:
        custom_logic.install_version(service, team, rule, author=author, approver=approver)
