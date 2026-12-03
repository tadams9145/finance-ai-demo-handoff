"""Plain-language summary of a pricing-review definition, written by code and never by a model.

Every block and every setting appears. Canvas positions and node identifiers do not, so moving
a block leaves the summary unchanged while any behavioural setting changes it.
"""

from collections.abc import Mapping
from typing import Annotated

from pydantic import Field

from .contracts import Binding, Node, Operation, Wire, Workflow, digest

_KIND = {
    "condition": "Condition",
    "operation": "Approved operation",
    "review": "Review",
    "publish": "Save result",
    "logic": "Custom logic",
    "subworkflow": "Subworkflow",
    "extension": "Extension",
}
Hex = Annotated[str, Field(pattern=r"^[0-9a-f]{64}$")]
_PORT = {"next": "then", "yes": "when yes", "no": "when no", "approved": "when approved"}


class SummaryBlock(Wire):
    label: str
    kind: str
    settings: list[str]


class PricingSummary(Wire):
    name: str
    description: str
    reads: list[str]
    ai_drafts: list[str]
    rules: list[str]
    decides: list[str]
    saves: list[str]
    access: list[str]
    blocks: list[SummaryBlock]
    connections: list[str]
    digest: Hex

    def text(self) -> list[str]:
        lines = [self.name, self.description]
        for title, part in (
            ("What it reads", self.reads),
            ("What AI drafts", self.ai_drafts),
            ("Which rules apply", self.rules),
            ("Who decides", self.decides),
            ("What is saved", self.saves),
            ("Access it needs", self.access),
            ("Connections", self.connections),
        ):
            lines += [title, *part]
        for block in self.blocks:
            lines += [f"{_KIND.get(block.kind, block.kind)}: {block.label}", *block.settings]
        return lines


def _is_ai(operation: Operation | None) -> bool:
    return operation is not None and operation.connection == "scripted-model"


def _source(binding: Binding, labels: Mapping[str, str]) -> str:
    where = "the request" if binding.source == "input" else f"“{labels.get(binding.source, '?')}”"
    field = ".".join([binding.field, *binding.path])
    return f"{field} from {where}"


def _settings(node: Node, ops: Mapping[str, Operation], labels: Mapping[str, str]) -> list[str]:
    lines = []
    op = ops.get(node.operation or "")
    if node.operation:
        named = f"“{op.label}” ({node.operation})" if op else node.operation
        lines.append(f"Runs {named}" + (", which writes an AI draft" if _is_ai(op) else ""))
    if node.kind == "condition":
        lines.append(f"Asks whether the value equals {node.equals!r}")
    for name, binding in sorted(node.bindings.items()):
        lines.append(f"{name} ← {_source(binding, labels)}")
    if node.review is not None:
        lines.append(f"Expires after {node.review.expires_after_seconds} seconds")
        lines.append(f"Refuses evidence older than {node.review.evidence_max_age_seconds} seconds")
    for pin in (node.logic, node.child, node.extension):
        if pin is not None:
            lines.append(f"Pinned dependency {digest(pin)}")
    return lines


def _names(spec: Workflow) -> dict[str, str]:
    """Plain names; a repeated label gets its block number so every line stays unambiguous."""
    counts: dict[str, int] = {}
    for node in spec.nodes:
        counts[node.label] = counts.get(node.label, 0) + 1
    return {
        node.id: node.label if counts[node.label] == 1 else f"{node.label} (block {index})"
        for index, node in enumerate(spec.nodes, start=1)
    }


def summarize(spec: Workflow, operations: Mapping[str, Operation]) -> PricingSummary:
    labels = _names(spec)
    ops = {
        n.operation: operations[n.operation]
        for n in spec.nodes
        if n.operation and n.operation in operations
    }
    ai = [n for n in spec.nodes if _is_ai(ops.get(n.operation or ""))]
    ai_ids = {n.id for n in ai}
    reviews = [n for n in spec.nodes if n.kind == "review"]
    saves = [n for n in spec.nodes if n.kind == "publish"]
    rules = [
        f"“{labels[n.id]}” checks whether the value equals {n.equals!r}"
        for n in spec.nodes
        if n.kind == "condition"
    ] + [
        f"“{labels[n.id]}” applies “{ops[n.operation].label}”"
        for n in spec.nodes
        if n.kind == "operation" and n.operation in ops and n.id not in ai_ids
    ]
    decides = [
        f"“{labels[n.id]}”: a person with review permission, who did not submit the request, "
        f"approves or returns it. It expires after {n.review.expires_after_seconds} seconds "
        f"and refuses evidence older than {n.review.evidence_max_age_seconds} seconds."
        for n in reviews
        if n.review is not None
    ] + [f"“{labels[n.id]}”: a person approves or returns it." for n in reviews if n.review is None]
    saved = [
        f"“{labels[n.id]}” saves {', '.join(sorted(n.bindings)) or 'nothing'} after approval."
        for n in saves
    ]
    ai_lines = [
        f"“{labels[n.id]}” writes an AI draft with “{ops[n.operation or ''].label}” from "
        + ", ".join(_source(b, labels) for _, b in sorted(n.bindings.items()))
        + ". The draft is shown to the reviewer only; it never sets the route, "
        "the decision or the saved result."
        for n in ai
    ] or ["No step drafts text with AI."]
    access = [
        f"“{op.label}” reads {', '.join(f.name for f in op.inputs)} "
        f"through the {op.connection} connection"
        for op in sorted(ops.values(), key=lambda item: item.id)
    ] + ["Reviewers need the review permission and the pricing approval level."]
    body = {
        "name": spec.name,
        "description": spec.description,
        "reads": [
            f"{f.name} ({f.type}{', required' if f.required else ', optional'})"
            for f in spec.inputs
        ],
        "ai_drafts": ai_lines,
        "rules": rules or ["No rules apply."],
        "decides": decides or ["Nobody reviews this workflow."],
        "saves": saved or ["Nothing is saved."],
        "access": access,
        "blocks": [
            {"label": labels[n.id], "kind": n.kind, "settings": _settings(n, ops, labels)}
            for n in spec.nodes
        ],
        "connections": sorted(
            f"“{labels.get(e.source, '?')}” {_PORT[e.port]} → “{labels.get(e.target, '?')}”"
            for e in spec.edges
        ),
    }
    return PricingSummary.model_validate({**body, "digest": digest(body)})
