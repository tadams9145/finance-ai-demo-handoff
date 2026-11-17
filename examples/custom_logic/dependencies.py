"""Build and verify child-release and extension projects over Studio HTTP."""

from eva_workflow_sdk.contracts import digest
from fixtures import result, support_input


def bindings(fields, source):
    return {field["name"]: {"source": source, "field": field["name"]} for field in fields}


def dependency_workflow(kind, identifier, inputs, outputs, example, pin_field, pin, material):
    return {
        "id": identifier,
        "name": identifier.replace("-", " ").capitalize(),
        "schema_version": 4,
        "logic_definitions": {},
        "inputs": inputs,
        "example_input": example,
        "nodes": [
            {
                "id": "step",
                "kind": kind,
                "label": "Run dependency",
                pin_field: pin,
                "bindings": bindings(inputs, "input"),
            },
            {
                "id": "publish",
                "kind": "publish",
                "label": "Publish result",
                "bindings": bindings(outputs, "step"),
            },
        ],
        "edges": [{"source": "step", "target": "publish"}],
        **material,
    }


def dependency_releases(author, reassignment):
    child = reassignment.release
    inputs = child.material.spec.model_dump(mode="json")["inputs"]
    child_spec = dependency_workflow(
        "subworkflow",
        "delegate-reassignment",
        inputs,
        [{"name": name} for name in ("queue", "reason", "remaining_minutes")],
        support_input(0),
        "child",
        {"release_id": child.id, "release_digest": child.digest},
        {"child_releases": {child.digest: child.model_dump(mode="json")}},
    )
    yield "child", author.publish(child_spec), {"child_digests": {child.id: child.digest}}
    examples = {
        "signed-add": {"left": 2, "right": 3},
        "record-local-value": {"value": "synthetic-service-example"},
    }
    for extension in author.request("GET", "/logic/extensions"):
        identifier = extension["id"]
        identity = digest(extension)
        spec = dependency_workflow(
            "extension",
            identifier,
            extension["inputs"],
            extension["outputs"],
            examples[identifier],
            "extension",
            {
                "id": identifier,
                "version": extension["version"],
                "digest": identity,
            },
            {"extensions": {identity: extension}},
        )
        yield (
            identifier,
            author.publish(spec),
            {
                "extension_digests": {
                    identity: {
                        field: extension[field] for field in ("id", "version", "kind", "effect")
                    }
                }
            },
        )


def verify_dependency(author, reviewer, worker, contract, label):
    inputs = {
        "child": support_input(52),
        "signed-add": {"left": -417, "right": 221},
        "record-local-value": {"value": "synthetic-ack-loss-" + worker.project.name},
    }[label]
    key = "dependency-" + worker.project.name
    admitted = worker.invoke("submit", key, inputs=inputs)
    run_id = admitted["run_id"]
    report = {"run_id": run_id}
    if label == "record-local-value":
        assert admitted["state"] == "blocked"
        assert author.run(run_id)["reason"]["code"] == "outcome_unknown"
        assert not worker.invoke("consume", key)["effect_recorded"]
        endpoint = f"/logic/runs/{run_id}/reconcile"
        verified = author.request("GET", endpoint + "?node_id=step")
        assert verified["run_id"] == run_id and verified["status"] == "confirmed"
        assert reviewer.request("POST", endpoint, {"node_id": "step"}, status=403)
        assert author.request("POST", endpoint, {"node_id": "step"}) == verified
        assert author.request("POST", endpoint, {"node_id": "step"}) == verified
        report["original_intent"] = verified["intent_key"]
    settled = worker.invoke("inspect", key)
    assert settled["state"] == "completed" and settled["run_id"] == run_id
    run = author.run(run_id)
    evidence = author.request("GET", f"/runs/{run_id}/evidence/{run['receipts']['step']}")
    fields = run["result"]["fields"]
    if label == "child":
        expected = result("standard", "within_target", 8)
        children = author.request("GET", f"/runs/{run_id}/children")
        assert len(children) == 1
        child = children[0]
        child_run = author.run(child["run_id"])
        assert child["release_digest"] in contract.release.material.spec.child_releases
        assert child["status"] == child_run["status"] == "completed"
        assert child_run["result"]["fields"] == expected
        assert child_run["id"] != run_id
        report["isolated_child_run"] = child_run["id"]
    elif label == "signed-add":
        expected = {"total": -196}
        assert evidence["extension"]["kind"] == "wasm_i32"
    else:
        expected = evidence["payload"]
        confirmation = expected["confirmation"]
        assert confirmation.startswith("synthetic_") and len(confirmation) == 34
        assert evidence["extension"]["reconciled"] is True
        assert evidence["extension"]["intent_key"] == report["original_intent"]
    assert fields == expected
    assert worker.invoke("replay", key)["run_id"] == run_id
    assert worker.invoke("consume", key)["effect_recorded"] is True
    assert worker.invoke("consume", key)["effect_recorded"] is False
    assert worker.effects() == {run_id: expected}
    return {**report, "status": "completed", "fields": fields}
