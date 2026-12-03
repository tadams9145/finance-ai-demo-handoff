"""The SDK and service share the same workflow validator."""

from typing import Any

from eva_workflow_sdk.contracts import Denied, Node, Operation, Workflow, check_payload
from eva_workflow_sdk.validation import projection_fields
from eva_workflow_sdk.validation import validate as validate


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
