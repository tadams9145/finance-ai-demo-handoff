"""Verified pure extension classification and synthetic service reconciliation."""

from typing import TYPE_CHECKING, Any, Literal

from eva_workflow_sdk.contracts import Extension
from eva_workflow_sdk.models import RunId

from . import logic_extensions, reviews
from .contracts import Denied, Name, Node, Wire, Workflow, check_payload, digest, encoded

if TYPE_CHECKING:
    from .runtime import Studio


class ReconcileRequest(Wire):
    node_id: Name


class ReconcileRecord(ReconcileRequest):
    run_id: RunId
    status: Literal["confirmed", "unconfirmed"]
    intent_key: str


def validate_extensions(spec: Workflow) -> None:
    for extension in spec.extensions.values():
        logic_extensions.validate_extension(extension.model_dump())


def _integrity() -> Denied:
    return Denied(
        "extension_integrity", "The extension intent or evidence failed verification.", 409
    )


def resolve(spec: Workflow, node: Node) -> Extension:
    if node.extension is None:
        raise _integrity()
    return spec.extensions[node.extension.digest]


def prepare_write(
    service: "Studio",
    team: str,
    run: dict[str, Any],
    node: Node,
    extension: Extension,
    values: dict[str, Any],
) -> dict[str, Any]:
    try:
        check_payload(extension.inputs, values)
        if len(encoded(values).encode()) > extension.limits.max_bytes:
            raise ValueError()
    except ValueError:
        raise Denied("extension_input", "Supply the declared synthetic-service input.") from None
    actor = run["_submitter"]
    reviews.authorize(service, team, actor, "read")
    reviews.authorize(service, team, actor, "submit")
    for permission in extension.permissions:
        reviews.authorize(service, team, actor, permission)
    if node.extension is None or extension.kind != "synthetic_service":
        raise _integrity()
    intents = run.setdefault("_service_intents", {})
    intent = {
        "key": "ext-" + digest([run["id"], node.id, node.extension.digest]),
        "pin": node.extension.model_dump(),
        "input_digest": digest(values),
        "intent_digest": digest({"extension": node.extension.digest, "inputs": values}),
    }
    prior = intents.get(node.id)
    if prior is None:
        intents[node.id] = intent
        return intent
    if {k: v for k, v in prior.items() if k != "reconciled"} != intent:
        raise _integrity()
    if "reconciled" not in prior:
        raise Denied(
            "outcome_unknown", "Inspect the original service intent before continuing.", 409
        )
    _, outcome = _outcome(service, team, run, node.id, actor)
    if outcome != prior["reconciled"]:
        raise _integrity()
    return dict(prior)


def _outcome(
    service: "Studio", team: str, run: dict[str, Any], node_id: str, actor: str
) -> tuple[dict[str, Any], dict[str, Any] | None]:
    if run.get("_submitter") != actor:
        raise Denied("permission_denied", "Use the original fixture submission identity.", 403)
    reviews.authorize(service, team, actor, "submit")
    reviews.authorize(service, team, actor, "synthetic_ledger_write")
    intent = run.get("_service_intents", {}).get(node_id)
    if intent is None:
        raise Denied("unavailable", "No service intent exists for this run step.", 404)
    extension = _intent_extension(service, team, run, node_id, intent)
    inspected = logic_extensions.inspect_synthetic(service, team, actor, intent["key"])
    saved = inspected["record"]
    if inspected["key"] != intent["key"] or (saved is None) != (inspected["status"] == "absent"):
        raise _integrity()
    return intent, _ledger_result(extension, intent, saved)


def _intent_extension(
    service: "Studio",
    team: str,
    run: dict[str, Any],
    node_id: str,
    intent: dict[str, Any],
) -> Extension:
    raw = service.release(team, run["release_id"])
    if raw["digest"] != run["release_digest"]:
        raise _integrity()
    spec = Workflow.model_validate(raw["material"]["spec"])
    node = next((item for item in spec.nodes if item.id == node_id), None)
    if (
        node is None
        or node.kind != "extension"
        or node.extension is None
        or node.extension.model_dump() != intent["pin"]
        or intent["key"] != "ext-" + digest([run["id"], node.id, node.extension.digest])
    ):
        raise _integrity()
    extension = resolve(spec, node)
    if extension.kind != "synthetic_service":
        raise _integrity()
    return extension


def _ledger_result(
    extension: Extension,
    intent: dict[str, Any],
    saved: dict[str, Any] | None,
) -> dict[str, Any] | None:
    if saved is None:
        return None
    try:
        if saved["key"] != intent["key"] or saved["intent_digest"] != intent["intent_digest"]:
            raise ValueError()
        check_payload(extension.outputs, saved["result"])
        if len(encoded(saved["result"]).encode()) > extension.limits.max_bytes:
            raise ValueError()
    except (KeyError, ValueError, TypeError):
        raise _integrity() from None
    return dict(saved["result"])


def _unknown_with_budget(run: dict[str, Any], node_id: str) -> bool:
    execution = run.get("_execution")
    return bool(
        run["status"] == "blocked"
        and run["next_node"] == node_id
        and (run["reason"] or {}).get("code") == "outcome_unknown"
        and execution
        and execution["phase"] == "dispatching"
        and execution["attempt"] < execution.get("max_attempts", 3)
        and execution["node_attempts"].get(node_id, 0) < 3
    )


def has_reconcilable_outcome(service: "Studio", team: str, run: dict[str, Any]) -> bool:
    """Park ancestors only when the recorded original intent can be confirmed."""
    node_id = run.get("next_node")
    if not node_id or not _unknown_with_budget(run, node_id):
        return False
    intent = run.get("_service_intents", {}).get(node_id)
    if not intent or "reconciled" in intent:
        return False
    try:
        extension = _intent_extension(service, team, run, node_id, intent)
        record = service.get("synthetic_ledger", intent["key"], team, required=False)
        return _ledger_result(extension, intent, record) is not None
    except (Denied, KeyError, ValueError, TypeError):
        return False


def reconcile(
    service: "Studio",
    team: str,
    actor: str,
    run_id: str,
    node_id: str,
    *,
    commit: bool,
) -> dict[str, Any]:
    with service.lock:
        reviews.authorize(service, team, actor, "read")
        if commit:
            reviews.authorize(service, team, actor, "author")
        run = service.get("run", run_id, team)
        intent, outcome = _outcome(service, team, run, node_id, actor)
        response = {
            "run_id": run_id,
            "node_id": node_id,
            "status": "confirmed" if outcome is not None else "unconfirmed",
            "intent_key": intent["key"],
        }
        if not commit or "reconciled" in intent:
            return response
        if not _unknown_with_budget(run, node_id):
            raise Denied("reconcile_conflict", "This run has no reconcilable unknown outcome.", 409)
        execution = run["_execution"]
        if outcome is not None:
            intent["reconciled"] = outcome
            execution["phase"] = "ready"
            execution["epoch"] += 1
            run.update(status="recovering", reason=None, finished_at=None)
            service._event(run, "recovery_queued")
            service.put("run", run_id, team, run)
        return response


def verify_receipt(
    service: "Studio",
    team: str,
    run: dict[str, Any],
    spec: Workflow,
    node: Node,
    receipt: dict[str, Any],
) -> None:
    evidence = receipt.get("extension")
    extension = resolve(spec, node)
    if not evidence or node.extension is None or evidence.get("pin") != node.extension.model_dump():
        raise _integrity()
    if evidence.get("kind") != extension.kind:
        raise _integrity()
    if extension.kind == "synthetic_service":
        intent = run.get("_service_intents", {}).get(node.id)
        if (
            not intent
            or intent["pin"] != evidence["pin"]
            or evidence.get("intent_key") != intent["key"]
            or bool(evidence.get("reconciled")) != ("reconciled" in intent)
            or receipt["request_digest"] != intent["input_digest"]
        ):
            raise _integrity()
        saved = service.get("synthetic_ledger", intent["key"], team)
        if (
            saved.get("key") != intent["key"]
            or saved.get("intent_digest") != intent["intent_digest"]
            or digest(saved.get("result")) != receipt["content_digest"]
        ):
            raise _integrity()
