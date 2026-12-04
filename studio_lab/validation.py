"""The SDK and service share the same workflow validator.

The service adds the pricing-review type check, so every refusal for that type is made
here and nowhere else.
"""

from typing import Any

from eva_workflow_sdk.contracts import Denied, Issue, Node, Operation, Workflow, check_payload
from eva_workflow_sdk.validation import projection_fields
from eva_workflow_sdk.validation import validate_graph as _validate_contract


def validate(spec: Workflow, catalog: dict[str, Operation]) -> list[Issue]:
    """Validate the shared contract, then the pricing-review type for the demo workflow."""
    from . import pricing_validation

    shared = _validate_contract(spec, catalog)
    if not pricing_validation.applies(spec):
        return shared
    # An operation outside the approved catalog keeps its existing refusal until approved.
    unavailable = {issue.node_id for issue in shared if issue.code == "operation_unavailable"}
    local = [
        issue
        for issue in pricing_validation.structure(spec)
        if issue.code != "pricing_operation_forbidden" or issue.node_id not in unavailable
    ]
    local.extend(
        Issue(
            code="operation_unavailable",
            message=(
                f"'{node.label}' uses an operation that has not been approved in this workspace. "
                "Remove this block or choose an approved pricing operation."
            ),
            node_id=node.id,
        )
        for node in spec.nodes
        if node.id in unavailable
    )
    # A block-local message replaces the shared wording for the same refusal.
    restated = {(issue.code, issue.node_id, issue.field) for issue in local}
    restated |= {(issue.code, None, None) for issue in local if issue.code == "cycle"}
    reviews = {node.id for node in spec.nodes if node.kind == "review"}
    if any(i.code == "pricing_block_duplicate" and i.node_id in reviews for i in local):
        restated.add(("review_count", None, None))
    return local + [
        issue for issue in shared if (issue.code, issue.node_id, issue.field) not in restated
    ]


def check_projection(
    spec: Workflow, pinned: dict[str, Any], node: Node, fields: dict[str, Any]
) -> None:
    """Check the entire projected result before committing a receipt or review packet."""
    try:
        sources = {binding.source for binding in node.bindings.values()}
        catalog = {
            source.operation: Operation.model_validate(pinned[source.operation])
            for source in spec.nodes
            if source.id in sources and source.operation
        }
        check_payload(projection_fields(spec, catalog, node), fields)
    except (KeyError, ValueError):
        raise Denied(
            "invalid_projection", "The mapped result exceeds its schema or payload bounds.", 422
        ) from None
