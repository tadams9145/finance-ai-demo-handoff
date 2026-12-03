"""Which certified workflow type, if any, a workflow belongs to.

A certified type is a pattern an analyst may build. Any other workflow is uncertified and
needs the separate right to author one.
"""

from . import pricing_demo
from .contracts import Workflow

# A type may reserve one workflow ID. Its protected operations accept no other.
_RESERVED_IDS = {pricing_demo.WORKFLOW_ID: "pricing-review"}


def certified_type_of(spec: Workflow) -> str | None:
    """Return the ID of the certified type this workflow belongs to, or None."""
    return _RESERVED_IDS.get(spec.id)
