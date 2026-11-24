"""Durable local calls to explicitly pinned child releases."""

from typing import TYPE_CHECKING, Any, Literal

from eva_workflow_sdk.models import RunId
from eva_workflow_sdk.origins import classify_origin
from eva_workflow_sdk.release_contract import ReleaseDigest, ReleaseId

from . import extension_calls, finance, reviews
from .contracts import Denied, Name, Node, Wire, Workflow, digest

if TYPE_CHECKING:
    from .runtime import Studio

_TERMINAL = {"completed", "blocked", "rejected"}


class WaitingChild(Exception):
    """The parent is parked until its independently scheduled child terminates."""

    def __init__(self) -> None:
        super().__init__("awaiting_child")


class ChildRun(Wire):
    node_id: Name
    run_id: RunId
    release_id: ReleaseId
    release_digest: ReleaseDigest
    status: Literal[
        "queued", "running", "recovering", "awaiting_review", "completed", "blocked", "rejected"
    ]


def _integrity() -> Denied:
    return Denied("child_integrity", "The child release or run failed its integrity check.", 409)


def verify_releases(
    service: "Studio",
    team: str,
    spec: Workflow,
    *,
    author: str | None = None,
    actor: str | None = None,
) -> None:
    from .custom_logic import workflow_access

    for release in spec.child_releases.values():
        saved = service.release(team, release.id)
        if author is None:
            from . import governance

            governance.require_active(service, team, release.id)
        if saved != release.model_dump() or finance.protected(release.material.spec):
            raise _integrity()
        if author is not None:
            workflow_access(service, team, author, release.material.spec, qualify=True)
        else:
            for operation in release.material.operations.values():
                service._assert_approved(team, operation)
        if actor is not None:
            for extension in release.material.spec.extensions.values():
                for permission in extension.permissions:
                    reviews.authorize(service, team, actor, permission)
        verify_releases(service, team, release.material.spec, author=author, actor=actor)


def _parent_link(
    parent: dict[str, Any],
    node_id: str,
    release_id: str,
    release_digest: str,
    inputs: dict[str, Any],
) -> dict[str, Any]:
    return {
        "parent_run_id": parent["id"],
        "parent_release_digest": parent["release_digest"],
        "node_id": node_id,
        "child_release_id": release_id,
        "child_release_digest": release_digest,
        "input_digest": digest(inputs),
    }


def _verified_child(
    service: "Studio",
    team: str,
    parent: dict[str, Any],
    node_id: str,
    child_id: str,
) -> dict[str, Any]:
    child = service.get("run", child_id, team)
    linked = _parent_link(
        parent, node_id, child["release_id"], child["release_digest"], child["inputs"]
    )
    request = service.get(
        "request", service.request_key(parent["_submitter"], "child-" + digest(linked)), team
    )
    if (
        child.get("_parent") != linked
        or parent.get("_child_intents", {}).get(node_id) != linked
        or child.get("_submitter") != parent["_submitter"]
        or request["run_id"] != child_id
        or request["digest"] != digest({"release": child["release_id"], "inputs": child["inputs"]})
    ):
        raise _integrity()
    return child


def dispatch(
    service: "Studio",
    team: str,
    parent: dict[str, Any],
    spec: Workflow,
    node: Node,
    inputs: dict[str, Any],
    epoch: int,
) -> tuple[dict[str, Any], str, dict[str, Any]]:
    if node.child is None:
        raise _integrity()
    release = spec.child_releases[node.child.release_digest]
    if release.id != node.child.release_id:
        raise _integrity()
    actor = parent["_submitter"]
    verify_releases(service, team, spec, actor=actor)
    reviews.authorize(service, team, actor, "submit")
    link = _parent_link(parent, node.id, release.id, release.digest, inputs)
    intents = parent.setdefault("_child_intents", {})
    existing_intent = intents.get(node.id)
    if existing_intent is None:
        intents[node.id] = link
        service.put("run", parent["id"], team, parent)
    elif existing_intent != link:
        raise _integrity()
    children = parent.setdefault("_children", {})
    child_id = children.get(node.id)
    if child_id is None:
        key = "child-" + digest(link)
        child_view = service._admit(
            team, release.id, inputs, key, durable=True, actor=actor, parent=link
        )
        child_id = child_view["id"]
        service._boundary("child_admitted", parent["id"], node.id)
        children[node.id] = child_id
    else:
        child_view = service.view(team, child_id)
    child = _verified_child(service, team, parent, node.id, child_id)
    if _pending_child(service, team, child):
        execution = parent["_execution"]
        service.assert_worker(team, parent["id"], epoch)
        parent["_child_wait"] = node.id
        parent["status"] = "recovering"
        # A planned child pause uses no recovery budget.
        execution["attempt"] -= 1
        execution["epoch"] += 1
        service.put("run", parent["id"], team, parent)
        raise WaitingChild()
    parent.pop("_child_wait", None)
    if child["status"] != "completed":
        # Retain the isolated child pointer even when execution cannot continue.
        service.put("run", parent["id"], team, parent)
        code = "child_rejected" if child["status"] == "rejected" else "child_blocked"
        raise Denied(code, "The child did not produce an approved or saved result.", 409)
    validate_completed(service, team, child)
    result = child_view["result"]
    if result is None:
        raise _integrity()
    payload = result["fields"]
    origin = classify_origin(origins=result["origins"].values())
    return (
        payload,
        origin,
        {
            "run_id": child_id,
            "release_id": release.id,
            "release_digest": release.digest,
            "receipt_id": result["receipt_id"],
            "result_digest": digest(payload),
        },
    )


def _pending_child(service: "Studio", team: str, child: dict[str, Any]) -> bool:
    return child["status"] not in _TERMINAL or extension_calls.has_reconcilable_outcome(
        service, team, child
    )


def waiting(service: "Studio", team: str, parent: dict[str, Any]) -> bool:
    node_id = parent.get("_child_wait")
    if node_id is None:
        return False
    try:
        child = _verified_child(service, team, parent, node_id, parent["_children"][node_id])
        return _pending_child(service, team, child)
    except (Denied, KeyError, ValueError):
        # Claiming the parent allows the ordinary worker to record the integrity failure.
        return False


def validate_completed(service: "Studio", team: str, child: dict[str, Any]) -> None:
    if child["status"] != "completed" or not child["result"]:
        raise _integrity()
    reviews.authorize(service, team, child["_submitter"], "submit")
    if child.get("_review_id"):
        saved = reviews.record(service, team, child["_review_id"])
        reviews.live(service, team, child, saved)
        if saved["status"] != "approved":
            raise _integrity()
    for node_id, child_id in child.get("_children", {}).items():
        validate_completed(service, team, _verified_child(service, team, child, node_id, child_id))


def read_children(service: "Studio", team: str, parent: dict[str, Any]) -> list[dict[str, Any]]:
    result: list[dict[str, Any]] = []
    routes = parent.get("_children", {})
    if not routes:
        return result
    release = service.release(team, parent["release_id"])
    if release["digest"] != parent["release_digest"]:
        raise _integrity()
    spec = Workflow.model_validate(release["material"]["spec"])
    nodes = {node.id: node for node in spec.nodes if node.kind == "subworkflow"}
    for node_id, child_id in routes.items():
        child = _verified_child(service, team, parent, node_id, child_id)
        node = nodes.get(node_id)
        if (
            node is None
            or node.child is None
            or node.child.release_id != child["release_id"]
            or node.child.release_digest != child["release_digest"]
        ):
            raise _integrity()
        result.append(
            {
                "node_id": node_id,
                "run_id": child_id,
                "release_id": child["release_id"],
                "release_digest": child["release_digest"],
                "status": child["status"],
            }
        )
    return result


def verify_receipt(
    service: "Studio",
    team: str,
    parent: dict[str, Any],
    node: Node,
    receipt: dict[str, Any],
) -> None:
    evidence = receipt.get("child")
    node_id = node.id
    if (
        not evidence
        or node.child is None
        or node.child.release_id != evidence["release_id"]
        or node.child.release_digest != evidence["release_digest"]
        or parent.get("_children", {}).get(node_id) != evidence["run_id"]
    ):
        raise _integrity()
    child = _verified_child(service, team, parent, node_id, evidence["run_id"])
    result = child.get("result")
    if (
        not result
        or child["status"] != "completed"
        or evidence["release_id"] != child["release_id"]
        or evidence["release_digest"] != child["release_digest"]
        or evidence["receipt_id"] != result["receipt_id"]
        or evidence["result_digest"] != receipt["content_digest"]
        or evidence["result_digest"] != digest(result["fields"])
    ):
        raise _integrity()
    service.receipt(team, child["id"], evidence["receipt_id"])
