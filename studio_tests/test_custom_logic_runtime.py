"""Server qualification, durable pure evaluation, and historical evidence."""

from copy import deepcopy

import pytest
from eva_workflow_sdk.contracts import Workflow, digest
from fastapi.testclient import TestClient

from studio_lab import logic_engine
from studio_lab.api import create_app
from studio_lab.runtime import Studio


class Interrupted(BaseException):
    pass


@pytest.fixture
def studio(tmp_path):
    service = Studio(tmp_path / "logic.sqlite")
    yield service
    service.close()


def identity(app, client, actor="author", team="lab"):
    token, session = app.state.sessions.mint(team, actor)
    client.cookies.set("studio_session", token)
    client.headers["x-studio-csrf"] = session["csrf"]


def literal(clause, value, kind="integer"):
    return {"id": clause, "op": "literal", "type": kind, "value": value}


def ref(clause, name):
    return {"id": clause, "op": "ref", "name": name}


def support(target=60):
    return {
        "id": "support-target",
        "label": "Support target",
        "description": "Fictional first-response policy.",
        "language": "eva.logic/1",
        "evaluator": "eva.eval/1",
        "profile": "bounded/1",
        "inputs": [{"name": "backlog", "type": "integer"}],
        "output_fields": [{"name": "deadline", "type": "integer"}],
        "constraints": {"backlog": {"minimum": 0}},
        "derived": [],
        "table": {
            "rows": [
                {
                    "id": "expedite",
                    "when": {
                        "id": "needs-expedite",
                        "op": "ge",
                        "args": [ref("backlog", "backlog"), literal("threshold", 5)],
                    },
                    "outputs": {"deadline": literal("fast-target", target)},
                }
            ],
            "otherwise": {"deadline": literal("ordinary-target", 120)},
        },
        "outputs": {},
        "cases": [
            {
                "id": "busy-case",
                "inputs": {"backlog": 7},
                "expect": {"kind": "output", "outputs": {"deadline": target}},
            },
            {
                "id": "ordinary-case",
                "inputs": {"backlog": 3},
                "expect": {"kind": "output", "outputs": {"deadline": 120}},
            },
        ],
    }


def division():
    rule = support()
    rule.update(
        id="division",
        table=None,
        constraints={},
        derived=[],
        inputs=[{"name": "denominator", "format": "decimal"}],
        output_fields=[{"name": "quotient", "format": "decimal"}],
        outputs={
            "quotient": {
                "id": "quotient",
                "op": "div",
                "scale": 2,
                "rounding": "half_up",
                "args": [literal("numerator", "2.0", "decimal"), ref("divisor", "denominator")],
            }
        },
        cases=[
            {
                "id": "valid",
                "inputs": {"denominator": "3.0"},
                "expect": {"kind": "output", "outputs": {"quotient": "0.67"}},
            },
            {
                "id": "zero",
                "inputs": {"denominator": "0.0"},
                "expect": {
                    "kind": "evaluation_error",
                    "code": "divide_by_zero",
                    "clause_id": "quotient",
                },
            },
        ],
    )
    return rule


def create_workflow(frozen, workflow_id="intake", *, review=False):
    definition = frozen["definition"]
    inputs = {field["name"]: field for field in definition["inputs"]}
    outputs = {field["name"]: field for field in definition["output_fields"]}
    pin = {key: frozen[key] for key in ("id", "version", "digest")}
    mapping = {name: {"source": "calculate", "field": name} for name in outputs}
    nodes = [
        {
            "id": "calculate",
            "kind": "logic",
            "label": "Calculate",
            "logic": pin,
            "bindings": {name: {"source": "input", "field": name} for name in inputs},
        }
    ]
    edges = [{"source": "calculate", "target": "output"}]
    if review:
        nodes.append(
            {
                "id": "review",
                "kind": "review",
                "label": "Review proposal",
                "review": {},
                "bindings": mapping,
            }
        )
        edges = [
            {"source": "calculate", "target": "review"},
            {"source": "review", "target": "output", "port": "approved"},
        ]
    nodes.append(
        {"id": "output", "kind": "publish", "label": "Publish result", "bindings": mapping}
    )
    return {
        "id": workflow_id,
        "name": workflow_id.capitalize(),
        "schema_version": 4,
        "inputs": definition["inputs"],
        "example_input": definition["cases"][0]["inputs"],
        "nodes": nodes,
        "edges": edges,
        "logic_definitions": {pin["digest"]: frozen},
    }


def save_rule(client, rule, revision=0, workflow="intake", reasons=None):
    return client.put(
        f"/api/logic/definitions/{rule['id']}",
        json={
            "revision": revision,
            "visibility": "private" if workflow else "shared",
            "workflow_id": workflow,
            "definition": rule,
            "case_reasons": reasons or {},
        },
    )


def publish_rule(client, record, acknowledgement=None):
    body = {"revision": record["revision"], "digest": record["digest"]}
    if acknowledgement is not None:
        body["acknowledgement"] = acknowledgement
    return client.post(f"/api/logic/definitions/{record['id']}/publish", json=body)


def save_workflow(client, workflow, revision=0):
    return client.put(
        f"/api/logic/workflows/{workflow['id']}",
        json={
            "revision": revision,
            "spec": workflow,
        },
    )


def publish_workflow(client, name, revision=1):
    return client.post(f"/api/workflows/{name}/publish", json={"revision": revision})


def submit(client, release, inputs, key):
    response = client.post(
        "/api/submissions",
        json={
            "release_id": release["id"],
            "inputs": inputs,
            "idempotency_key": key,
        },
    )
    assert response.status_code == 202, response.json()
    return response.json()


def read(client, run):
    response = client.get(f"/api/runs/{run['id']}")
    assert response.status_code == 200, response.json()
    return response.json()


def evidence(client, run):
    receipt = run["receipts"]["calculate"]
    response = client.get(f"/api/runs/{run['id']}/evidence/{receipt}")
    assert response.status_code == 200, response.json()
    return response.json()


def checked(response, status=200):
    assert response.status_code == status, response.json()
    return response.json()


def test_private_review_shared_v1_adoption_then_only_intake_v2(studio):
    app = create_app(studio)
    with TestClient(app) as author, TestClient(app) as observer, TestClient(app) as reviewer:
        identity(app, author)
        identity(app, observer, "observer")
        identity(app, reviewer, "reviewer")
        rule = support()
        draft = checked(save_rule(author, rule))
        assert save_rule(author, rule).status_code == 409
        assert save_rule(observer, rule).status_code == 403

        path = "/api/logic/definitions/support-target"
        batch = checked(
            author.post(
                path + "/test",
                json={
                    "revision": draft["revision"],
                    "digest": draft["digest"],
                },
            )
        )
        assert batch["passed"] and batch["coverage"] == {"rows": ["expedite"], "otherwise": True}
        assert batch["digest"] == digest(rule) and batch["revision"] == 1
        assert (
            author.post(path + "/test", json={"revision": 1, "digest": "0" * 64}).status_code == 409
        )

        frozen = checked(publish_rule(author, draft))
        assert frozen["version"] == 1 and frozen["definition"] == rule
        assert checked(observer.get(path + "/versions")) == []
        assert observer.get(path + "/versions/1").status_code == 404
        assert checked(observer.get("/api/logic/definitions")) == []

        draft_workflow = create_workflow(frozen, review=True)
        assert save_workflow(author, create_workflow(frozen, "reassignment")).status_code == 403
        checked(save_workflow(author, draft_workflow))
        release = checked(publish_workflow(author, "intake"))
        release_path = f"/api/releases/{release['id']}"
        assert checked(author.get(release_path + "/contract"))["schema_version"] == 2
        for endpoint in (
            "/api/workflows/intake",
            "/api/workflows/intake/bundle",
            release_path + "/contract",
            release_path + "/integration?language=python",
        ):
            assert observer.get(endpoint).status_code in {403, 404}
        assert all(
            item["spec"]["id"] != "intake" for item in checked(observer.get("/api/workflows"))
        )

        run = submit(author, release, {"backlog": 19}, "private-support-unseen")
        assert studio.work_next()
        paused = read(observer, run)
        assert paused["status"] == "awaiting_review"
        assert evidence(observer, paused)["logic"]["explanation"]["selected_row"] == "expedite"
        approval = paused["approval"]
        review_url = f"/api/reviews/{approval['review_id']}/decisions"
        decision = {
            "decision": "approve",
            "packet_digest": approval["packet_digest"],
            "reason": "Verified the calculated target.",
            "idempotency_key": "support-review-key",
        }
        assert author.post(review_url, json=decision).status_code == 403
        checked(reviewer.post(review_url, json=decision))
        assert studio.work_next()
        completed = read(observer, run)
        assert completed["result"]["fields"] == {"deadline": 60}
        assert completed["result"]["review"] == "approved"

        promoted_draft = checked(save_rule(author, rule, revision=1, workflow=None))
        assert checked(observer.get(path + "/versions")) == []
        assert checked(publish_rule(author, promoted_draft)) == frozen
        assert checked(observer.get(path + "/versions/1")) == frozen
        assert observer.get(release_path + "/contract").status_code == 403

        checked(save_workflow(author, create_workflow(frozen, "reassignment")))
        reassignment = checked(publish_workflow(author, "reassignment"))
        assert (
            checked(observer.get(f"/api/releases/{reassignment['id']}/contract"))["schema_version"]
            == 2
        )
        assert {row["workflow_id"] for row in checked(observer.get(path + "/usage"))} == {
            "reassignment"
        }
        v2_rule = support(45)
        assert (
            save_rule(author, v2_rule, revision=2, workflow=None).json()["code"]
            == "case_reason_required"
        )
        updated = checked(
            save_rule(
                author,
                v2_rule,
                revision=2,
                workflow=None,
                reasons={"busy-case": "Update fictional target to 45 minutes."},
            )
        )
        new = checked(publish_rule(author, updated))
        assert new["version"] == 2
        audit = studio.get("logic_case_audit", "support-target:3", "lab")["changes"]["busy-case"]
        assert audit["before"]["expect"]["outputs"] == {"deadline": 60}
        assert audit["after"]["expect"]["outputs"] == {"deadline": 45}
        checked(save_workflow(author, create_workflow(new, review=True), revision=1))
        latest = checked(publish_workflow(author, "intake", revision=2))
        assert latest["version"] == 2

        intake = submit(author, latest, {"backlog": 16}, "support-v2-unseen")
        redirect = submit(author, reassignment, {"backlog": 12}, "support-v1-unseen")
        assert studio.work_next()
        assert studio.work_next()
        assert evidence(observer, read(observer, intake))["payload"] == {"deadline": 45}
        assert read(observer, redirect)["result"]["fields"] == {"deadline": 60}
        assert read(observer, run)["result"] == completed["result"]

        identity(app, observer, "observer", "other")
        assert checked(observer.get(path + "/versions")) == []
        assert observer.get(f"/api/runs/{run['id']}").status_code == 404


def test_coverage_and_import_explicit_qualification(studio):
    app = create_app(studio)
    with TestClient(app) as author:
        identity(app, author)
        rule = support()
        rule["cases"].pop()
        draft = checked(save_rule(author, rule, workflow=None))
        assert publish_rule(author, draft).json()["code"] == "case_coverage"
        rule = support()
        draft = checked(save_rule(author, rule, revision=1, workflow=None))
        frozen = checked(publish_rule(author, draft))
        checked(save_workflow(author, create_workflow(frozen)))
        bundle = checked(author.get("/api/workflows/intake/bundle"))
        assert bundle["version"] == 2

        identity(app, author, team="other")
        expected = checked(author.post("/api/logic/import/preview", json={"document": bundle}))
        assert expected["valid"]
        imported = checked(author.post("/api/logic/import", json={"document": bundle}), 201)
        assert imported["spec"] == expected["workflow"]
        path = "/api/logic/definitions/support-target"
        assert checked(author.get(path))["definition"] == frozen["definition"]
        assert checked(author.get(path + "/versions")) == []
        assert publish_workflow(author, "intake").json()["code"] == "logic_unpublished"
        qualification = "/api/logic/workflows/intake/qualify"
        assert author.post(qualification, json={"revision": 2}).status_code == 409
        assert checked(author.post(qualification, json={"revision": 1})) == [frozen]
        release = checked(publish_workflow(author, "intake"))
        assert release["material"]["operations"] == {}
        assert author.post("/api/logic/import", json={"document": bundle}).status_code == 409


@pytest.mark.parametrize(
    "stage", ["before_dispatch", "after_dispatch", "before_commit", "after_commit"]
)
def test_verified_evaluation_recovery_and_read_only_history(tmp_path, monkeypatch, stage):
    path = tmp_path / "restart.sqlite"
    service = Studio(path)
    app = create_app(service)
    with TestClient(app) as client:
        identity(app, client)
        rule = division()
        record = checked(save_rule(client, rule))
        frozen = checked(publish_rule(client, record))
        checked(save_workflow(client, create_workflow(frozen)))
        release = checked(publish_workflow(client, "intake"))
        run = submit(client, release, {"denominator": "4.0"}, "division-recovery-key")

    def boundary(point, _run, node=""):
        if point == stage and node == "calculate":
            raise Interrupted()

    service._boundary = boundary
    with pytest.raises(Interrupted):
        service.work_next()
    prior = service.get("run", run["id"], "lab")
    committed = prior["receipts"].get("calculate")
    assert prior["_execution"]["phase"] == ("ready" if committed else "evaluating")
    service.close()

    service = Studio(path)
    try:
        if committed:
            monkeypatch.setattr(
                logic_engine,
                "evaluate_definition",
                lambda *_: pytest.fail("Committed evidence must not recompute."),
            )
        assert service.view("lab", run["id"])["status"] == "recovering"
        assert service.work_next()
        result = service.view("lab", run["id"])
        assert result["result"]["fields"] == {"quotient": "0.50"}
        assert result["execution"]["step_attempts"]["calculate"] == (1 if committed else 2)
        stored = service.receipt("lab", run["id"], result["receipts"]["calculate"])
        assert stored["logic"]["pin"]["digest"] == frozen["digest"]
        if committed:
            assert committed == stored["id"]
        with TestClient(create_app(service)) as client:
            identity(client.app, client)
            assert evidence(client, read(client, run))["payload"] == {"quotient": "0.50"}
            assert (
                submit(client, release, {"denominator": "4.0"}, "division-recovery-key")["id"]
                == run["id"]
            )
    finally:
        service.close()


def test_failed_calculation_is_historical_evidence_and_never_a_review(studio, monkeypatch):
    app = create_app(studio)
    with TestClient(app) as client:
        identity(app, client)
        saved = checked(save_rule(client, division()))
        frozen = checked(publish_rule(client, saved))
        checked(save_workflow(client, create_workflow(frozen, review=True)))
        release = checked(publish_workflow(client, "intake"))
        run = submit(client, release, {"denominator": "0.0"}, "division-failure")
        assert studio.work_next()
        monkeypatch.setattr(
            logic_engine,
            "evaluate_definition",
            lambda *_: pytest.fail("Historical failure must not recompute."),
        )
        completed = read(client, run)
        assert completed["status"] == "blocked"
        assert completed["reason"]["code"] == "divide_by_zero"
        assert completed.get("approval") is None and completed["result"] is None
        receipt = evidence(client, completed)
        assert receipt["logic"]["error"]["clause_id"] == "quotient"
        assert receipt["payload"] == {}
        events = checked(client.get(f"/api/runs/{run['id']}/events"))
        assert "denominator" not in str(events) and "quotient" not in str(events)


def test_stream_limits_and_depth_keep_legacy_boundary(studio):
    app = create_app(studio)
    with TestClient(app) as client:
        identity(app, client)
        rule = support()
        valid = {
            "revision": 0,
            "visibility": "private",
            "workflow_id": "intake",
            "definition": rule,
            "case_reasons": {},
        }
        import json

        raw = json.dumps(valid).encode()
        path = "/api/logic/definitions/support-target"
        headers = {"content-type": "application/json"}
        over_limit = (chunk for chunk in (b" " * 262144, b" " * 262144, raw))
        assert client.put(path, content=over_limit, headers=headers).status_code == 413
        over_legacy = (chunk for chunk in (b" " * 65536, raw))
        assert (
            client.put("/api/workflows/intake", content=over_legacy, headers=headers).status_code
            == 413
        )
        padded = (chunk for chunk in (b" " * 65536, raw))
        assert client.put(path, content=padded, headers=headers).status_code == 200
        deep = b'{"a":' + b"[" * 70 + b"0" + b"]" * 70 + b"}"
        assert client.put(path, content=deep, headers=headers).json() == {
            "detail": "invalid_request"
        }


def test_logic_source_hash_rejects_raw_and_imported_pin_tampering(studio):
    app = create_app(studio)
    with TestClient(app) as client:
        identity(app, client)
        record = checked(save_rule(client, support()))
        frozen = checked(publish_rule(client, record))
        original = create_workflow(frozen)
        spec = deepcopy(original)
        spec["logic_definitions"][frozen["digest"]]["definition"]["label"] = "Tampered"
        assert save_workflow(client, spec).status_code == 422
        assert (
            Workflow.model_validate(original).logic_definitions[frozen["digest"]].definition
            == support()
        )


def test_retired_evaluator_blocks_new_execution_but_preserves_review(studio, monkeypatch):
    app = create_app(studio)
    with TestClient(app) as author, TestClient(app) as reviewer:
        identity(app, author)
        identity(app, reviewer, "reviewer")
        saved = checked(save_rule(author, division()))
        frozen = checked(publish_rule(author, saved))
        checked(save_workflow(author, create_workflow(frozen, review=True)))
        release = checked(publish_workflow(author, "intake"))
        run = submit(author, release, {"denominator": "4.0"}, "division-retired-pause")
        assert studio.work_next()
        paused = read(author, run)
        receipt = evidence(author, paused)
        monkeypatch.setattr(logic_engine, "EVALUATOR", "eva.eval/2")
        assert evidence(author, paused) == receipt
        approval = paused["approval"]
        decision = {
            "decision": "approve",
            "packet_digest": approval["packet_digest"],
            "reason": "Verified exact previously calculated evidence.",
            "idempotency_key": "division-retired-review",
        }
        checked(reviewer.post(f"/api/reviews/{approval['review_id']}/decisions", json=decision))
        assert studio.work_next()
        assert read(author, run)["result"]["fields"] == {"quotient": "0.50"}
        uncomputed = submit(author, release, {"denominator": "4.0"}, "division-retired-new-run")
        assert studio.work_next()
        assert read(author, uncomputed)["reason"]["code"] == "unsupported_evaluator"
        assert evidence(author, uncomputed)["logic"]["error"]["code"] == "unsupported_evaluator"
