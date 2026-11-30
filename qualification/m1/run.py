"""Exercise the permitted authoring, fixture reads and provisional scorer in one run."""

import hashlib
import json
from collections import Counter
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Any

from eva_workflow_sdk.authoring import (
    LOCAL_ENVIRONMENT,
    LOCAL_PROFILE,
    LOCAL_PROFILE_DIGEST,
    LOCAL_WORKFLOW_ID,
    BuildRequest,
    BuildResult,
    compile_acr,
    source_digest,
)

from studio_lab.m1_fixtures import (
    Corpus,
    ExtractionInput,
    Request,
    build_corpus,
    content_digest,
    permute_corpus,
    project_extraction,
)
from studio_lab.m1_fixtures.observations import (
    ObservationContext,
    ProjectedReceipt,
    bind_extraction_observation,
)
from studio_lab.m1_read_broker import (
    FIXTURE_NOW,
    GET_ACR,
    OPEN_PRICE_CHANGE,
    PRODUCT_DIGESTS,
    AdmissionRequest,
    CorpusFixtureSource,
    FixtureCaseBinding,
    FixtureReadBroker,
    Observation,
    ReadCounts,
    ReadDenial,
    SourceHandle,
    fixture_release,
)

from .gateway import evaluate_isolated
from .predictions import case_prediction, verify_reply
from .preview import PREVIEW_CASE, packet_example
from .scorecard import ORACLE, CaseValue, ProvisionalKey, Score, score

ROOT = Path(__file__).resolve().parents[2]
SAMPLE = ROOT / "examples" / "m1-authoring"
GOLD = "sha256:81f1a5c79ac92189078da434d9bc041c6f82ce70b8dac05f663eae8034a9c584"
TEAM, APP, SCOPE, WORKER = "fixture-team", "fixture-submit", "fixture-case-scope", "fixture-worker"


def compiled_fixture() -> BuildResult:
    source = (SAMPLE / "acr_with_sdk.py").read_bytes()
    result = compile_acr(
        source,
        BuildRequest(
            source_digest(source),
            LOCAL_WORKFLOW_ID,
            LOCAL_ENVIRONMENT,
            LOCAL_PROFILE,
            LOCAL_PROFILE_DIGEST,
        ),
        at=FIXTURE_NOW,
    )
    if (
        not result.fixture_build_verified
        or result.declaration_digest != GOLD
        or result.declaration != json.loads((SAMPLE / "acr.declaration.json").read_bytes())
    ):
        raise ValueError("Compiled fixture differs from the pinned ACR example.")
    return result


def execution_identity(result: BuildResult) -> tuple[dict[str, Any], str]:
    """Bind executed fixture code separately from the signed authoring profile's descriptors."""
    files = [
        *sorted((ROOT / "studio_lab/m1_fixtures").glob("*.py")),
        *(
            ROOT / "studio_lab" / name
            for name in ("m1_read_broker.py", "m1_read_broker_types.py", "contracts.py")
        ),
        *sorted((ROOT / "qualification/m1").glob("*.py")),
    ]
    manifest = {
        "compiled_fixture": result.artifact_digest,
        "broker_product_digests": dict(PRODUCT_DIGESTS),
        "implementation_files": {
            file.relative_to(ROOT).as_posix(): hashlib.sha256(file.read_bytes()).hexdigest()
            for file in files
        },
    }
    return manifest, "sha256:" + content_digest(manifest)


@dataclass(frozen=True)
class AdmittedCase:
    case_id: str
    request: Request
    changes: list[str]
    projection: ExtractionInput
    observation: Observation
    change_observation: Observation


def _receipt(broker: FixtureReadBroker, handle: SourceHandle | ReadDenial) -> Observation:
    if isinstance(handle, ReadDenial):
        raise ValueError(f"Fixture read denied: {handle.code}")
    observation = broker.observation(handle)
    if isinstance(observation, ReadDenial):
        raise ValueError(f"Fixture receipt unusable: {observation.code}")
    return observation


def read_corpus(corpus: Corpus, fixture_id: str) -> list[AdmittedCase]:
    release = fixture_release(fixture_id, TEAM, APP)
    bindings = [
        FixtureCaseBinding(case.request.acr_id, SCOPE, case.request.edition)
        for case in corpus.cases
    ]
    broker = FixtureReadBroker(
        CorpusFixtureSource(corpus, bindings),
        releases=[release],
        admitted_cases=bindings,
        workers=[WORKER],
    )
    admitted = []
    for case, binding in zip(corpus.cases, bindings, strict=True):
        run = "run-" + case.case_id
        worker = broker.admit(
            AdmissionRequest(
                run, TEAM, APP, fixture_id, binding.acr_id, binding.scope, binding.edition, WORKER
            )
        )
        if isinstance(worker, ReadDenial):
            raise ValueError(f"Fixture admission failed: {worker.code}")
        first = _receipt(broker, worker.read(GET_ACR))
        second = _receipt(broker, worker.read(OPEN_PRICE_CHANGE, first.handle))
        request = Request.from_wire(first.projection)
        changes = second.projection["open_changes"]
        if (
            second.inputs != (first.handle,)
            or second.projection["agreement_id"] != request.agreement_id
            or not isinstance(changes, list)
            or not all(isinstance(v, str) for v in changes)
        ):
            raise ValueError("Second read has no matching first receipt.")
        if (
            worker.read(GET_ACR) != first.handle
            or worker.read(OPEN_PRICE_CHANGE, first.handle) != second.handle
            or broker.counts(run) != ReadCounts(2, 2, 2)
        ):
            raise ValueError("Replaying the fixture reads did not reuse their receipts.")
        admitted.append(
            AdmittedCase(
                case.case_id,
                request,
                changes,
                project_extraction(request, corpus.attachments),
                first,
                second,
            )
        )
    return admitted


@dataclass
class Evaluated:
    values: list[CaseValue]
    responses: dict[str, str]
    metadata: dict[str, Any]
    preview: dict[str, object] | None
    case_evidence: list[dict[str, object]]


def evaluate(corpus: Corpus, fixture_id: str) -> Evaluated:
    admitted = read_corpus(corpus, fixture_id)
    responses = evaluate_isolated([case.projection for case in admitted])
    values, fingerprints, gateway = [], {}, {}
    spans = 0
    preview = None
    case_evidence: list[dict[str, object]] = []
    for case, response in zip(admitted, responses, strict=True):
        reply = verify_reply(response, case.projection)
        if case.case_id == PREVIEW_CASE:
            preview = packet_example(case.request, case.projection, reply, corpus.attachments)
        first = case.observation
        context = ObservationContext(
            first.handle.run,
            fixture_id.removeprefix("sha256:"),
            "extract-" + case.case_id,
            (
                ProjectedReceipt(
                    first.handle.ref,
                    (
                        "/agreement_id",
                        "/lines/item",
                        "/lines/requested_price",
                        "/lines/currency",
                        "/attachments",
                    ),
                ),
            ),
            FIXTURE_NOW,
            FIXTURE_NOW,
        )
        observed = bind_extraction_observation(context, reply)
        if (
            observed.binding.inputs[0].receipt_ref != first.handle.ref
            or observed.input_digest != reply.input_digest
        ):
            raise ValueError("Model observation has no matching input receipt.")
        gateway = {
            "requested_model": observed.requested_model,
            "served_model": observed.served_model,
            "prompt": observed.prompt_pin,
            "prompt_digest": observed.prompt_digest,
            "schema": observed.schema_pin,
            "schema_digest": observed.schema_digest,
            "config_digest": observed.config_digest,
            "usage": observed.usage_unavailable_reason,
        }
        values.append(
            case_prediction(case.case_id, case.request, case.changes, reply, case.projection)
        )
        case_evidence.append(
            {
                "case_id": case.case_id,
                "run": observed.binding.run_ref,
                "execution_identity": fixture_id,
                "model_request_ref": observed.binding.request_ref,
                "source_observations": [
                    {
                        "product": obs.intent.product,
                        "descriptor_digest": obs.product_digest,
                        "intent_ref": obs.intent.ref,
                        "receipt_ref": obs.handle.ref,
                        "inputs": [h.ref for h in obs.inputs],
                        "content_digest": obs.content_digest,
                        "source_version": obs.source_version,
                        "edition": obs.intent.edition,
                        "source_as_of": obs.source_as_of.isoformat(),
                    }
                    for obs in (first, case.change_observation)
                ],
                "projected_fields": list(observed.binding.inputs[0].field_paths),
                "model_input_receipt_ref": observed.binding.inputs[0].receipt_ref,
                "normalized_fixture_material": [
                    {
                        "artifact_ref": ref.artifact_ref,
                        "source_version": ref.source_version,
                        "text_digest": content_digest(text),
                    }
                    for ref, text in zip(
                        case.request.attachments, case.projection.attachments, strict=True
                    )
                ],
                "input_digest": observed.input_digest,
                "output_digest": observed.output_digest,
                "prompt_digest": observed.prompt_digest,
                "schema_digest": observed.schema_digest,
                "config_digest": observed.config_digest,
                "status": observed.disposition,
                "usage": observed.usage_unavailable_reason,
            }
        )
        fingerprints[case.case_id] = content_digest(response)
        spans += len(reply.spans)
    return Evaluated(
        values,
        fingerprints,
        {"observations": len(values), "verified_spans": spans, "gateway": gateway},
        preview,
        case_evidence,
    )


def shifted_labels(key: ProvisionalKey) -> ProvisionalKey:
    labels = key.cases
    return type(key).model_validate(
        {
            "suite": key.suite,
            "approval": key.approval,
            "cases": [
                other.model_dump() | {"case_id": row.case_id}
                for row, other in zip(labels, labels[1:] + labels[:1], strict=True)
            ],
        }
    )


def _counts(scored: Score) -> dict[str, object]:
    return {**asdict(scored), "meets_provisional_thresholds": scored.passes_provisional_thresholds}


def qualify(*, include_case_evidence: bool = False) -> dict[str, Any]:
    compiled = compiled_fixture()
    manifest, fixture_id = execution_identity(compiled)
    corpus = build_corpus()
    actual = evaluate(corpus, fixture_id)
    key, key_sha = ProvisionalKey.load()
    baseline = score(key, actual.values)
    # Replace labels in the scorer, then run the predictor again on unchanged inputs.
    swapped = shifted_labels(key)
    again = evaluate(corpus, fixture_id)
    negative = score(swapped, again.values)
    alternate, mapping = permute_corpus(corpus)
    control = evaluate(alternate, fixture_id)
    rekeyed_score = score(key.rekey(mapping), control.values)
    saved_preview = json.loads((ROOT / "studio-ui/src/fixtures/m1-acr-packet.json").read_bytes())
    controls = {
        "studio_example_matches_observed_case": actual.preview is not None
        and saved_preview == actual.preview,
        "key_read_denied_by_os_in_each_adapter_run": True,
        "shuffled_labels_leave_responses_unchanged": actual.responses == again.responses
        and actual.values == again.values,
        "shuffled_labels_change_scores": negative.extraction_passed < baseline.extraction_passed
        and negative.routing_passed < baseline.routing_passed,
        "changed_ids_filenames_order_preserve_responses": {
            mapping[k]: v for k, v in actual.responses.items()
        }
        == control.responses,
        "independently_remapped_key_preserves_scores": (
            rekeyed_score.passes_provisional_thresholds
            and rekeyed_score.extraction_passed == baseline.extraction_passed
            and rekeyed_score.routing_passed == baseline.routing_passed
        ),
        "read_replay_reused_each_receipt": True,
    }
    report = {
        "scope": "local-synthetic-scorer-mechanics",
        "passes": baseline.passes_provisional_thresholds and all(controls.values()),
        "owner_status": {
            "C24": "pending",
            "Finance_key": "provisional",
            "release": "held",
            "SEC_donor": "not_qualified",
        },
        "profile_compilation": {
            "source": compiled.source_digest,
            "declaration": compiled.declaration_digest,
            "behavior": compiled.behavior_digest,
            "policy_bindings": compiled.policy_bindings_digest,
            "build": compiled.artifact_digest,
            "fixture_review": compiled.source_attestation_ref,
            "lock_entries": len(compiled.lock),
            "steps": len(compiled.ordered_steps),
            "declaration_bytes": len(compiled.declaration_bytes),
        },
        "fixture_execution": {
            "identity": fixture_id,
            "manifest": manifest,
            "release_equivalence": "unqualified",
            **actual.metadata,
        },
        "inputs": {
            "cases": len(corpus.cases),
            "unique_documents": len(corpus.attachments),
            "document_links": sum(len(c.request.attachments) for c in corpus.cases),
            "source_root": "studio_lab/m1_fixtures",
            "scoring_key": ORACLE.relative_to(ROOT).as_posix(),
            "corpus_sha256": corpus.content_digest,
            "permuted_corpus_sha256": alternate.content_digest,
            "key_sha256": key_sha,
        },
        "prediction_digest": content_digest(actual.responses),
        "scored_statuses": dict(
            sorted(Counter(value.extraction_status for value in actual.values).items())
        ),
        "score": _counts(baseline),
        "shuffled_label_score": _counts(negative),
        "remapped_score": _counts(rekeyed_score),
        "controls": controls,
    }
    result = {**report, "qualification_digest": "sha256:" + content_digest(report)}
    if include_case_evidence:
        # Intent and receipt references are unique to this invocation.
        result["case_evidence"] = actual.case_evidence
        result["case_evidence_digest"] = "sha256:" + content_digest(actual.case_evidence)
    return result
