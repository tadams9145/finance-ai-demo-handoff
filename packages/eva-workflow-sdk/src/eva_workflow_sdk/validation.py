"""Validate the same authoring contract at save, publish, and run admission."""

from .contracts import (
    Edge,
    FieldSpec,
    Issue,
    Node,
    Operation,
    Workflow,
    assignable,
    bound_schema,
    check_payload,
    check_value,
    fields_map,
    safe_field,
)
from .logic_contract import logic_fields


def projection_fields(spec: Workflow, catalog: dict[str, Operation], node: Node) -> list[FieldSpec]:
    """Resolve projected field contracts from a validated workflow's pinned sources."""
    nodes = {source.id: source for source in spec.nodes}
    fields: list[FieldSpec] = []
    for name, binding in sorted(node.bindings.items()):
        if binding.source == "input":
            source = fields_map(spec.inputs)
        else:
            source_node = nodes[binding.source]
            if source_node.logic:
                definition = spec.logic_definitions[source_node.logic.digest].definition
                source = fields_map(logic_fields(definition, "outputs"))
            elif source_node.operation is not None:
                source = fields_map(catalog[source_node.operation].outputs)
            else:
                source = {"outcome": FieldSpec(name="outcome")}
        field, required = bound_schema(source, binding)
        fields.append(field.model_copy(update={"name": name, "required": required}))
    return fields


def validate(spec: Workflow, catalog: dict[str, Operation]) -> list[Issue]:
    issues: list[Issue] = []

    def add(code: str, message: str, node: str | None = None, field: str | None = None) -> None:
        issues.append(Issue(code=code, message=message, node_id=node, field=field))

    try:
        check_payload(spec.inputs, spec.example_input)
    except ValueError:
        add("input_schema", "Example inputs must match the workflow input fields.")
        return issues
    nodes = {n.id: n for n in spec.nodes}
    if len(nodes) != len(spec.nodes) or "input" in nodes:
        add("node_identity", "Use unique step IDs; 'input' is reserved.")
        return issues
    parents: dict[str, set[str]] = {n: set() for n in nodes}
    outgoing: dict[str, list[Edge]] = {n: [] for n in nodes}
    for edge in spec.edges:
        if edge.source not in nodes or edge.target not in nodes or edge.source == edge.target:
            add(
                "edge_target",
                "Connect two different steps that exist in this workflow.",
                edge.source,
            )
            continue
        parents[edge.target].add(edge.source)
        outgoing[edge.source].append(edge)
    roots = [n for n in nodes if not parents[n]]
    if len(roots) != 1:
        add("entry_count", "Connect every step into one workflow with a single starting step.")
    order: list[str] = []
    ready = roots[:]
    while ready:
        ready_node = ready.pop(0)
        if ready_node in order:
            continue
        order.append(ready_node)
        ready.extend(n for n in nodes if n not in order and parents[n] and parents[n] <= set(order))
    if len(order) != len(nodes):
        add("cycle", "Loops are not supported in this demo. Remove the circular connection.")
    dominators: dict[str, set[str]] = {}
    outputs: dict[str, dict[str, FieldSpec]] = {"input": fields_map(spec.inputs)}
    draft_nodes = {
        n.id
        for n in spec.nodes
        if n.operation in catalog and catalog[n.operation].connection == "scripted-model"
    }
    derived_drafts: set[str] = set()
    for key in order:
        node = nodes[key]
        predecessors = parents[key]
        dominators[key] = (
            {"input"}
            if not predecessors
            else set.intersection(*(dominators[p] | {p} for p in predecessors))
        )
        expected: dict[str, FieldSpec | None] = {}
        required_fields: set[str] = set()
        if node.kind == "operation":
            op = catalog.get(node.operation or "")
            if op is None:
                add(
                    "operation_unavailable",
                    "Choose an approved operation from this team's catalog.",
                    key,
                )
                expected = {}
            else:
                expected = dict(fields_map(op.inputs))
                required_fields = {f.name for f in op.inputs if f.required}
                outputs[key] = fields_map(op.outputs)
        elif node.kind == "logic" and node.logic is not None:
            frozen = spec.logic_definitions.get(node.logic.digest)
            if frozen is None:
                add("logic_unavailable", "Choose a pinned logic definition.", key)
            else:
                expected = dict(fields_map(logic_fields(frozen.definition, "inputs")))
                required_fields = {
                    f.name for f in logic_fields(frozen.definition, "inputs") if f.required
                }
                outputs[key] = fields_map(logic_fields(frozen.definition, "outputs"))
            if any(b.source in draft_nodes | derived_drafts for b in node.bindings.values()):
                derived_drafts.add(key)
        elif node.kind == "condition":
            expected = {"value": None}
            required_fields = {"value"}
            outputs[key] = {"outcome": FieldSpec(name="outcome")}
            if node.equals is None:
                add("condition_value", "Enter the value this condition should match.", key)
        else:
            expected = dict.fromkeys(node.bindings)
            outputs[key] = {}
            if not node.bindings:
                add("empty_result", "Map at least one field into the saved result.", key)
        if node.kind != "operation" and node.operation is not None:
            add("unexpected_operation", "Only operation steps may name an operation.", key)
        if node.kind != "condition" and node.equals is not None:
            add("unexpected_condition", "Only a condition may declare a comparison.", key)
        if set(node.bindings) - set(expected) or required_fields - set(node.bindings):
            add("bindings", "Map every required input, and remove undeclared fields.", key)
        for field, binding in node.bindings.items():
            if node.kind in ("publish", "review") and not safe_field(field):
                add("field_name", "Use a simple field name.", key, field)
            if binding.source not in dominators.get(key, set()):
                add(
                    "binding_order",
                    "The source must finish before this step on every possible path.",
                    key,
                    field,
                )
            try:
                source_schema, source_required = bound_schema(
                    outputs.get(binding.source, {}), binding
                )
            except (KeyError, ValueError):
                add("binding_field", "Choose an existing output field.", key, field)
            else:
                target = expected.get(field)
                if target and (
                    not assignable(source_schema, target) or target.required and not source_required
                ):
                    add(
                        "binding_type",
                        "Use a compatible source that supplies every required value.",
                        key,
                        field,
                    )
                if node.kind == "condition":
                    try:
                        if (
                            not source_required
                            or source_schema.nullable
                            or source_schema.type in ("array", "object")
                        ):
                            raise ValueError("Conditions require a present scalar.")
                        check_value(source_schema, node.equals)
                    except ValueError:
                        add(
                            "condition_type",
                            "Compare a required scalar with a matching value.",
                            key,
                            field,
                        )
            if (
                binding.source in draft_nodes
                and node.kind not in ("publish", "review", "logic")
                or binding.source in derived_drafts
                and node.kind not in ("publish", "logic")
            ):
                add(
                    "draft_authority",
                    "AI drafts can only be saved as annotations, not used as facts or decisions.",
                    key,
                    field,
                )
        ports = [e.port for e in outgoing[key]]
        required = (
            ["yes", "no"]
            if node.kind == "condition"
            else []
            if node.kind == "publish"
            else ["approved"]
            if node.kind == "review"
            else ["next"]
        )
        if sorted(ports) != sorted(required):
            add(
                "connections",
                "Conditions need Yes and No exits; operations need one Next exit; saved results are terminal.",
                key,
            )
    reviews = [n for n in spec.nodes if n.kind == "review"]
    if len(reviews) > 1:
        add("review_count", "This version supports one review step per workflow.")
    for node in spec.nodes:
        if (node.kind == "review") != (node.review is not None):
            add("review_policy", "Only review steps require a review policy.", node.id)
    if len(reviews) == 1:
        review = reviews[0]
        targets = outgoing[review.id]
        if len(targets) != 1 or nodes.get(targets[0].target, review).kind != "publish":
            add(
                "review_exit",
                "Approval must lead directly to a saved result; rejection ends the run.",
                review.id,
            )
        for node in spec.nodes:
            if node.kind == "publish" and (
                review.id not in dominators.get(node.id, set()) or node.bindings != review.bindings
            ):
                add(
                    "review_binding",
                    "Every result must use the exact reviewed fields and follow review.",
                    node.id,
                )
    return issues
