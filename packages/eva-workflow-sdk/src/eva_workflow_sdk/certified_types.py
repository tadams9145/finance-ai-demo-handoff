"""Certified workflow types: the patterns an analyst may build, as portable data.

A certified type names the blocks a workflow may contain (its roles) and the graphs it
accepts (its variants). `structure` reports every way a workflow departs from its type,
whatever its block IDs are. Every certified type has exactly one review, which every saved
result follows, and at most one AI draft, which only the reviewer sees and nothing else reads.
Both are checked when the type is defined, so no certified workflow can be built without them.

A workflow belongs to a type through the pin it carries, or because the type reserves its
workflow ID. A block is matched to its role by its kind and, for an operation or a rule, by
which one it runs. A type therefore has at most one condition, one review, one saved result,
and one block for each operation or rule.
"""

from collections.abc import Iterable
from typing import Annotated, Any, Literal

from pydantic import Field, model_validator

from .contracts import Issue, Name, Node, Wire, Workflow, digest

Digest = Annotated[str, Field(pattern=r"^[a-f0-9]{64}$")]
Label = Annotated[str, Field(min_length=1, max_length=40)]
Sentence = Annotated[str, Field(min_length=1, max_length=200)]

# The review packet field that carries the one labelled AI draft.
AI_DRAFT_FIELD = "ai_summary"


class TypeUnavailable(ValueError):
    """A workflow names a certified type that is unknown here or does not match its pin."""


class TypePin(Wire):
    """What a workflow carries to say which certified type it was built as."""

    id: Name
    version: Annotated[int, Field(ge=1)]
    digest: Digest


class TypeRole(Wire):
    """One block a workflow of this type may contain."""

    role: Name
    node: Name  # this block's ID in every variant
    label: Label  # the plain name a refusal uses, such as "Finance rules"
    detail: Sentence  # one line of help beside the block in the palette
    kind: Literal["condition", "operation", "review", "publish", "logic"]
    operation: Name | None = None
    logic_id: Name | None = None  # a rule block accepts any approved version of this rule
    required: bool = True
    ai_draft: bool = False
    connect: Sentence  # one way to connect this block correctly
    draft_use: Sentence  # completes "An AI draft may not ...", such as "be saved in the result"

    @model_validator(mode="after")
    def coherent(self) -> "TypeRole":
        if (self.kind == "operation") != (self.operation is not None):
            raise ValueError("An operation role names its operation; no other role does.")
        if (self.kind == "logic") != (self.logic_id is not None):
            raise ValueError("A rule role names its rule; no other role does.")
        if self.ai_draft and self.kind != "operation":
            raise ValueError("Only an operation can write an AI draft.")
        if self.kind in ("review", "publish") and not self.required:
            raise ValueError("The review and the saved result are always required.")
        return self

    def key(self) -> tuple[str, str | None]:
        return (self.kind, self.operation if self.kind == "operation" else self.logic_id)


class CertifiedType(Wire):
    schema_version: Literal[1] = 1
    id: Name
    version: Annotated[int, Field(ge=1)]
    label: Label
    noun: Label  # how a refusal names a workflow of this type, such as "pricing review"
    description: Annotated[str, Field(max_length=400)] = ""
    workflow_id: Name | None = None  # set when the type accepts exactly one workflow ID
    code_prefix: Name = "type"  # refusal codes are "<prefix>_block_missing" and so on
    roles: Annotated[list[TypeRole], Field(min_length=2, max_length=12)]
    variants: Annotated[list[Workflow], Field(min_length=1, max_length=4)]

    @model_validator(mode="after")
    def coherent(self) -> "CertifiedType":
        for values in (
            [role.role for role in self.roles],
            [role.node for role in self.roles],
            [role.key() for role in self.roles],
        ):
            if len(set(values)) != len(values):
                raise ValueError("Each role needs its own name, block ID and kind or operation.")
        kinds = [role.kind for role in self.roles]
        if kinds.count("review") != 1 or kinds.count("publish") != 1:
            raise ValueError("A certified type has exactly one review and one saved result.")
        if sum(role.ai_draft for role in self.roles) > 1:
            raise ValueError("A certified type has at most one AI draft.")
        by_node = {role.node: role for role in self.roles}
        review = next(role for role in self.roles if role.kind == "review")
        save = next(role for role in self.roles if role.kind == "publish")
        draft = next((role for role in self.roles if role.ai_draft), None)
        optional_sets = []
        for variant in self.variants:
            if self.workflow_id is not None and variant.id != self.workflow_id:
                raise ValueError("Every variant uses the reserved workflow ID.")
            if (variant.inputs, variant.schema_version) != (
                self.variants[0].inputs,
                self.variants[0].schema_version,
            ):
                raise ValueError("Every variant has the same request fields.")
            present = {node.id for node in variant.nodes}
            if not present <= set(by_node) or any(
                role.required and role.node not in present for role in self.roles
            ):
                raise ValueError("A variant contains exactly the type's blocks.")
            for node in variant.nodes:
                if _key(node) != by_node[node.id].key():
                    raise ValueError("A variant block does not match its role.")
            edges = {(edge.source, edge.port, edge.target) for edge in variant.edges}
            if (review.node, "approved", save.node) not in edges:
                raise ValueError("Approval leads to the saved result.")
            if draft is not None and draft.node in present:
                if [e.source for e in variant.edges if e.target == review.node] != [draft.node]:
                    raise ValueError("The AI draft is the step just before the review.")
                if any(
                    binding.source == draft.node
                    for node in variant.nodes
                    for binding in node.bindings.values()
                ):
                    raise ValueError("No block may read the AI draft.")
            optional_sets.append(frozenset(present - {r.node for r in self.roles if r.required}))
        if len(set(optional_sets)) != len(optional_sets):
            raise ValueError("Each variant has a different set of optional blocks.")
        return self

    def pin(self) -> TypePin:
        return TypePin(id=self.id, version=self.version, digest=digest(self))


def applicable(spec: Workflow, known: Iterable[CertifiedType]) -> CertifiedType | None:
    """Return the certified type a workflow belongs to, or None for an uncertified workflow.

    A pin that names an unknown type, a different version of a known one, or a type other
    than the one that reserves this workflow's ID is refused, never ignored.
    """
    types = list(known)
    reserved = next((kind for kind in types if kind.workflow_id == spec.id), None)
    pin: TypePin | None = getattr(spec, "certified_type", None)
    if pin is None:
        return reserved
    pinned = next((kind for kind in types if kind.pin() == pin), None)
    if pinned is None or reserved not in (None, pinned):
        raise TypeUnavailable("This workflow's certified type is not available here.")
    if pinned.workflow_id not in (None, spec.id):
        raise TypeUnavailable("This certified type accepts a different workflow ID.")
    return pinned


def _key(node: Node) -> tuple[str, str | None]:
    if node.kind == "operation":
        return ("operation", node.operation)
    if node.kind == "logic":
        return ("logic", node.logic.id if node.logic is not None else None)
    return (node.kind, None)


def _a(noun: str) -> str:
    return f"{'an' if noun[:1].lower() in 'aeiou' else 'a'} {noun}"


def _capital(text: str) -> str:
    return text[:1].upper() + text[1:]


def _listed(items: list[str], last: str) -> str:
    return items[0] if len(items) == 1 else f"{', '.join(items[:-1])} {last} {items[-1]}"


def _accepted(kind: CertifiedType) -> str:
    names: list[str] = []
    for role in kind.roles:
        name = {"operation": "the approved operations", "logic": "the approved rules"}.get(
            role.kind, f"the {role.label}"
        )
        if name not in names:
            names.append(name)
    return _listed(names, "and")


def _settings(node: Node, names: dict[str, str]) -> dict[str, Any]:
    """The part of a block that decides what it reads and does, with sources renamed."""
    return {
        "kind": node.kind,
        "operation": node.operation,
        "equals": node.equals,
        "reviewed": node.review is not None,
        "pins": [node.logic is not None, node.child is not None, node.extension is not None],
        "bindings": {
            field: {**binding.model_dump(), "source": names.get(binding.source, binding.source)}
            for field, binding in sorted(node.bindings.items())
        },
    }


def _exits(spec: Workflow, node_id: str, names: dict[str, str]) -> list[tuple[str, str]]:
    return sorted(
        (edge.port, names.get(edge.target, edge.target))
        for edge in spec.edges
        if edge.source == node_id
    )


def _reaches(spec: Workflow, start: str, goal: str) -> bool:
    seen: set[str] = set()
    pending = [start]
    while pending:
        current = pending.pop()
        if current == goal:
            return True
        if current not in seen:
            seen.add(current)
            pending.extend(edge.target for edge in spec.edges if edge.source == current)
    return False


def _assigned(spec: Workflow, kind: CertifiedType) -> tuple[dict[str, Node], list[Issue]]:
    by_key = {role.key(): role for role in kind.roles}
    prefix, noun = kind.code_prefix, kind.noun
    roles: dict[str, Node] = {}
    issues: list[Issue] = []
    for node in spec.nodes:
        role = by_key.get(_key(node))
        if node.kind in ("subworkflow", "extension") or (node.kind == "logic" and role is None):
            issues.append(
                Issue(
                    code=f"{prefix}_block_forbidden",
                    message=(
                        f"'{node.label}' is a custom block. {_capital(_a(noun))} accepts only "
                        f"{_accepted(kind)}. Remove this block."
                    ),
                    node_id=node.id,
                )
            )
        elif role is None and node.kind == "operation":
            choices = [f"the {r.label}" for r in kind.roles if r.kind == "operation"]
            fix = f"Replace it with {_listed(choices, 'or')}." if choices else "Remove this block."
            issues.append(
                Issue(
                    code=f"{prefix}_operation_forbidden",
                    message=(
                        f"'{node.label}' uses an operation that is not part of {_a(noun)}. {fix}"
                    ),
                    node_id=node.id,
                )
            )
        elif role is None:
            issues.append(
                Issue(
                    code=f"{prefix}_block_forbidden",
                    message=(
                        f"'{node.label}' is a block that is not part of {_a(noun)}. "
                        f"{_capital(_a(noun))} accepts only {_accepted(kind)}. "
                        "Remove this block."
                    ),
                    node_id=node.id,
                )
            )
        elif role.role in roles:
            issues.append(
                Issue(
                    code=f"{prefix}_block_duplicate",
                    message=(
                        f"'{node.label}' is a second {role.label} block. "
                        f"{_capital(_a(noun))} has exactly one. Remove this block."
                    ),
                    node_id=node.id,
                )
            )
        else:
            roles[role.role] = node
    for role in kind.roles:
        if role.required and role.role not in roles:
            issues.append(
                Issue(
                    code=f"{prefix}_block_missing",
                    message=(
                        f"This {noun} has no {role.label} block. Every {noun} needs one. "
                        f"Add the {role.label} block and connect it."
                    ),
                )
            )
    return roles, issues


def _variant(kind: CertifiedType, roles: dict[str, Node]) -> Workflow:
    """The accepted graph with the same optional blocks, or the fullest one when none has."""
    optional = {role.node for role in kind.roles if not role.required}
    present = {role.node for role in kind.roles if role.role in roles} & optional
    for variant in kind.variants:
        if {node.id for node in variant.nodes} & optional == present:
            return variant
    return max(kind.variants, key=lambda variant: len(variant.nodes))


def canonical(spec: Workflow, kind: CertifiedType) -> dict[str, Any]:
    """Describe a workflow independently of block IDs, order, labels, positions and timing."""
    roles, _ = _assigned(spec, kind)
    nodes = {role.role: role.node for role in kind.roles}
    names = {node.id: nodes[role] for role, node in roles.items()}
    return {
        "id": spec.id if kind.workflow_id is not None else None,
        "schema_version": spec.schema_version,
        "inputs": [field.model_dump() for field in spec.inputs],
        "dependencies": [
            sorted(frozen.id for frozen in spec.logic_definitions.values()),
            sorted(spec.child_releases),
            sorted(spec.extensions),
        ],
        "nodes": sorted(
            (names.get(node.id, node.id), _settings(node, names)) for node in spec.nodes
        ),
        "edges": sorted(
            (names.get(edge.source, edge.source), edge.port, names.get(edge.target, edge.target))
            for edge in spec.edges
        ),
    }


def structure(spec: Workflow, kind: CertifiedType) -> list[Issue]:
    """Return every way this workflow departs from its certified type.

    Each refusal names the block by its label, the rule it broke and one way to fix it,
    and shows no internal identifier.
    """
    roles, issues = _assigned(spec, kind)
    prefix, noun = kind.code_prefix, kind.noun
    hyphenated = noun.replace(" ", "-")
    by_role = {role.role: role for role in kind.roles}
    expected = _variant(kind, roles)
    blueprint = {node.id: node for node in expected.nodes}
    names = {node.id: by_role[role].node for role, node in roles.items()}
    draft_role = next((role for role in kind.roles if role.ai_draft), None)
    review_role = next(role for role in kind.roles if role.kind == "review")
    draft = roles.get(draft_role.role) if draft_role is not None else None
    if spec.inputs != expected.inputs or spec.schema_version != expected.schema_version:
        issues.append(
            Issue(
                code=f"{prefix}_inputs",
                message=(
                    f"The request fields of this workflow are not the {hyphenated} request "
                    f"fields. Choose the {hyphenated} type again to restore them."
                ),
            )
        )
    for node in spec.nodes:
        role = next((by_role[name] for name, owner in roles.items() if owner is node), None)
        drafted = [
            field
            for field, binding in node.bindings.items()
            if draft is not None and binding.source == draft.id
        ]
        for field in drafted:
            assert draft_role is not None
            use = role.draft_use if role is not None else "feed another block"
            issues.append(
                Issue(
                    code="draft_authority",
                    message=(
                        f"'{node.label}' reads the {draft_role.label}. An AI draft is shown to "
                        f"the reviewer as a labelled draft and may not {use}. "
                        f"Disconnect the {draft_role.label} from this block."
                    ),
                    node_id=node.id,
                    field=field,
                )
            )
        if role is None or role.node not in blueprint:
            continue
        model = blueprint[role.node]
        if not drafted and _settings(node, names) != _settings(model, {}):
            issues.append(
                Issue(
                    code=f"{prefix}_block_settings",
                    message=(
                        f"'{node.label}' does not use the {hyphenated} settings of the "
                        f"{role.label} block. Replace it with a new {role.label} block "
                        "from the palette."
                    ),
                    node_id=node.id,
                )
            )
        wanted = _exits(expected, model.id, {})
        actual = _exits(spec, node.id, names)
        if actual != wanted:
            loops = any(
                (edge.port, names.get(edge.target, edge.target)) not in wanted
                and _reaches(spec, edge.target, node.id)
                for edge in spec.edges
                if edge.source == node.id
            )
            if loops:
                message = (
                    f"'{node.label}' connects back to an earlier block. "
                    f"{_capital(_a(noun))} runs each block once, so loops are not allowed. "
                    "Remove that connection."
                )
            else:
                message = (
                    f"'{node.label}' is not connected the way {_a(noun)} requires. {role.connect}"
                )
            if role.ai_draft:
                message += (
                    " Only the reviewer may see the AI draft. It cannot decide a route "
                    f"or enter the saved result. Connect the {role.label} to {review_role.label}."
                )
            issues.append(
                Issue(
                    code="cycle" if loops else f"{prefix}_connection",
                    message=message,
                    node_id=node.id,
                )
            )
    if not issues and canonical(spec, kind) != canonical(expected, kind):
        issues.append(
            Issue(
                code=f"{prefix}_structure",
                message=(
                    f"This workflow does not match the {hyphenated} type. Choose the "
                    f"{hyphenated} type again and rebuild it from the palette."
                ),
            )
        )
    return issues


def annotation_source(spec: Workflow, kind: CertifiedType) -> str | None:
    """Name the block whose AI draft the reviewer may see, from the pinned graph alone."""
    draft_role = next((role for role in kind.roles if role.ai_draft), None)
    reviews = [node for node in spec.nodes if node.kind == "review"]
    if draft_role is None or len(reviews) != 1:
        return None
    before = [edge.source for edge in spec.edges if edge.target == reviews[0].id]
    models = [
        node
        for node in spec.nodes
        if node.kind == "operation" and node.operation == draft_role.operation
    ]
    if len(models) != 1 or before != [models[0].id]:
        return None
    return models[0].id


def saved_fields[Value](
    spec: Workflow, kind: CertifiedType, fields: dict[str, Value], origins: dict[str, str]
) -> tuple[dict[str, Value], dict[str, str]]:
    """Return what an approval of this packet lets a certified workflow save.

    The save carries what the reviewer saw less the one labelled AI draft. Whether a draft
    may be present comes from the pinned graph, never from the packet itself.
    """
    review = next((node for node in spec.nodes if node.kind == "review"), None)
    extra = set(fields) - set(review.bindings if review else ())
    allowed = {AI_DRAFT_FIELD} if annotation_source(spec, kind) else set()
    if (
        set(fields) != set(origins)
        or extra - allowed
        or any(origins[name] != "ai_draft" or not isinstance(fields[name], str) for name in extra)
        or any(origins[name] == "ai_draft" for name in set(fields) - extra)
    ):
        raise ValueError("The reviewed fields do not match the certified workflow.")
    return (
        {name: value for name, value in fields.items() if name not in extra},
        {name: origin for name, origin in origins.items() if name not in extra},
    )
