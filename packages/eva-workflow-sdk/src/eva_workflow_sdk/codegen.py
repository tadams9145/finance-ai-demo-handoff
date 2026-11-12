"""Generate static wire types from a validated, data-only workflow bundle."""

import json
from typing import Literal

from .bundles import WorkflowBundle
from .contracts import FieldSpec, ValueSchema, bound_schema, fields_map

TypeLanguage = Literal["python", "typescript"]

_TYPES: dict[TypeLanguage, dict[str, str]] = {
    "python": {"string": "str", "number": "float", "integer": "int", "boolean": "bool"},
    "typescript": {
        "string": "string",
        "number": "number",
        "integer": "number",
        "boolean": "boolean",
    },
}


def _validated_bundle(bundle: WorkflowBundle) -> WorkflowBundle:
    # In-memory bundle models are mutable, including their nested lists and mappings.
    try:
        return WorkflowBundle.load(bundle.dumps())
    except (ValueError, TypeError, RecursionError):
        raise ValueError(
            "Invalid workflow bundle. Check the contracts, tests and digest."
        ) from None


def _published_fields(bundle: WorkflowBundle) -> dict[str, list[FieldSpec]]:
    """Resolve each terminal's result.fields with the runtime's path and presence rules."""
    workflow = bundle.content.workflow
    catalog = {operation.id: operation for operation in bundle.content.operations}
    sources = {"input": fields_map(workflow.inputs)}
    for node in workflow.nodes:
        if node.operation:
            sources[node.id] = fields_map(catalog[node.operation].outputs)
        elif node.kind == "condition":
            sources[node.id] = {"outcome": FieldSpec(name="outcome")}
    published: dict[str, list[FieldSpec]] = {}
    for node in sorted(workflow.nodes, key=lambda item: item.id):
        if node.kind == "publish":
            fields = []
            for name, binding in sorted(node.bindings.items()):
                field, required = bound_schema(sources[binding.source], binding)
                fields.append(field.model_copy(update={"name": name, "required": required}))
            published[node.id] = fields
    return published


class _TypeWriter:
    def __init__(self, language: TypeLanguage) -> None:
        self.language = language
        self.declarations: list[str] = []
        self.nested_count = 0
        self.imports = {"TypedDict"}
        self.floating_enum = False

    def value(self, schema: ValueSchema) -> str:
        if schema.type == "object":
            self.nested_count += 1
            result = f"WorkflowObject{self.nested_count}"
            self.object(result, schema.properties)
        elif schema.type == "array":
            assert schema.items is not None
            item = self.value(schema.items)
            result = f"list[{item}]" if self.language == "python" else f"Array<{item}>"
        else:
            result = _TYPES[self.language][schema.type]
            if schema.enum:
                if self.language == "typescript":
                    result = " | ".join(
                        json.dumps(value, ensure_ascii=True) for value in schema.enum
                    )
                elif any(type(value) is float for value in schema.enum):
                    self.floating_enum = True
                else:
                    self.imports.add("Literal")
                    result = f"Literal[{', '.join(repr(value) for value in schema.enum)}]"
        if schema.nullable:
            result += " | None" if self.language == "python" else " | null"
        return result

    def object(
        self,
        name: str,
        fields: list[FieldSpec],
        comment: str = "",
        other_branch_fields: tuple[str, ...] = (),
    ) -> None:
        lines: list[str] = []
        for field in fields:
            annotation = self.value(field)
            if self.language == "python":
                if not field.required:
                    self.imports.add("NotRequired")
                    annotation = f"NotRequired[{annotation}]"
                lines.append(f"        {field.name!r}: {annotation},")
            else:
                optional = "" if field.required else "?"
                lines.append(f"  {json.dumps(field.name)}{optional}: {annotation};")
        # TypeScript otherwise accepts object literals that combine keys from distinct union members.
        lines.extend(f"  {json.dumps(field)}?: never;" for field in other_branch_fields)
        if self.language == "python":
            declaration = [f"{name} = TypedDict(", f'    "{name}",', "    {", *lines, "    },", ")"]
        elif fields:
            declaration = [f"export interface {name} {{", *lines, "}"]
        else:
            declaration = [f"export type {name} = Record<string, never>;"]
        if comment:
            declaration.insert(0, comment)
        self.declarations.append("\n".join(declaration))


def generate_types(bundle: WorkflowBundle, language: TypeLanguage) -> str:
    """Return Python 3.12 or TypeScript types for inputs and completed result fields."""
    if language not in _TYPES:
        raise ValueError("Choose python or typescript for type generation.")
    bundle = _validated_bundle(bundle)
    writer = _TypeWriter(language)
    workflow = bundle.content.workflow
    published = _published_fields(bundle)
    comment = "#" if language == "python" else "//"
    writer.object("WorkflowInput", workflow.inputs)
    outputs = []
    published_names = {field.name for fields in published.values() for field in fields}
    for index, (node_id, fields) in enumerate(published.items(), start=1):
        name = "WorkflowOutput" if len(published) == 1 else f"WorkflowOutputBranch{index}"
        other_fields = (
            tuple(sorted(published_names - {field.name for field in fields}))
            if language == "typescript"
            else ()
        )
        writer.object(
            name, fields, f"{comment} Completed result.fields from {node_id}", other_fields
        )
        outputs.append(name)
    if len(outputs) > 1:
        prefix = "" if language == "python" else "export type "
        suffix = "" if language == "python" else ";"
        writer.declarations.append(f"{prefix}WorkflowOutput = {' | '.join(outputs)}{suffix}")
    header = [
        f"{comment} Generated from workflow {workflow.id}.",
        f"{comment} Runtime validation enforces exact keys, formats, enum membership and bounds.",
        f"{comment} Date and decimal wire values are strings. Types grant no execution or approval authority.",
    ]
    if language == "typescript":
        header.append(
            f"{comment} Enable strict and exactOptionalPropertyTypes for the closest match."
        )
    if writer.floating_enum:
        header.append(f"{comment} Python represents floating-point enums as float.")
    if language == "python":
        header.extend(["", f"from typing import {', '.join(sorted(writer.imports))}"])
    return "\n".join(header) + "\n\n\n" + "\n\n\n".join(writer.declarations) + "\n"
