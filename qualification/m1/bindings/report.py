"""Local evidence for specific bindings. A matching field never implies release equivalence."""

from collections import Counter
from collections.abc import Callable
from dataclasses import asdict
from inspect import getdoc, signature
from typing import Any

from eva_workflow_sdk.authoring import source_digest
from eva_workflow_sdk.authoring._canonical import read_json
from eva_workflow_sdk.authoring._registry import load_local_registry

from studio_lab import m1_read_broker as broker
from studio_lab.contracts import digest
from studio_lab.m1_fixtures import Corpus, build_corpus, content_digest
from studio_lab.m1_fixtures.contracts import LineFacts, Request, canonical_bytes
from studio_lab.m1_fixtures.drafts import DraftInput, DraftPrompt, DraftReply, render_draft
from studio_lab.m1_fixtures.observations import (
    ModelObservation,
    ObservationContext,
    ProjectedReceipt,
    run_observed_draft,
)
from studio_lab.m1_read_broker_types import FRESHNESS

from .. import scorecard, screen
from ..run import (
    ROOT,
    AdmittedCase,
    Evaluated,
    compiled_fixture,
    evaluate,
    execution_identity,
    read_corpus,
)

BROKER = "studio_lab/m1_read_broker.py"
DESCRIPTORS = "studio_lab/m1_read_broker_types.py"
CONTRACTS = "studio_lab/m1_fixtures/contracts.py"
ADAPTER = "studio_lab/m1_fixtures/adapter.py"
OBSERVATIONS = "studio_lab/m1_fixtures/observations.py"
DRAFTS = "studio_lab/m1_fixtures/drafts.py"
RUN = "qualification/m1/run.py"
SCORE = "qualification/m1/scorecard.py"


def _files(*paths: str) -> dict[str, str]:
    return {path: source_digest((ROOT / path).read_bytes()) for path in paths}


def _accepts(decode: Callable[[object], object], value: object) -> bool:
    try:
        decode(value)
    except ValueError:
        return False
    return True


def _observation_metadata(value: ModelObservation) -> dict[str, Any]:
    return {
        "model": value.requested_model,
        "served_model": value.served_model,
        "prompt": value.prompt_pin,
        "prompt_digest": value.prompt_digest,
        "schema": value.schema_pin,
        "schema_digest": value.schema_digest,
        "config_digest": value.config_digest,
        "usage": value.usage_unavailable_reason,
    }


class _Report:
    def __init__(self) -> None:
        self.rows: list[dict[str, Any]] = []
        self.compiled = compiled_fixture()
        self.registry = load_local_registry()
        self.lock = self.compiled.lock

    def add(
        self,
        pin: str,
        runtime: dict[str, Any],
        identities: dict[str, Any],
        *,
        compiler_overrides: dict[str, Any] | None = None,
        representation: dict[str, tuple[Any, Any]] | None = None,
        references: tuple[str, ...] = (),
        notes: dict[str, str] | None = None,
        evidence_links: dict[str, str] | None = None,
    ) -> None:
        locked_digest = self.lock[pin]
        original = read_json(self.registry.artifacts[locked_digest])
        comparison = original["definition"] | (compiler_overrides or {})
        representation = representation or {}
        notes = notes or {}
        evidence_links = evidence_links or {}
        fields = []
        for name in sorted(comparison.keys() | runtime.keys()):
            left, right = comparison.get(name), runtime.get(name)
            compiler_present, runtime_present = name in comparison, name in runtime
            same_value = canonical_bytes(left) == canonical_bytes(right)
            if not (compiler_present and runtime_present):
                status = "unverified"
            elif name in references and same_value:
                status = "reference_agreement"
            elif name in representation and (left, right) == representation[name]:
                status = "representation_only"
            elif same_value:
                status = "semantic_agreement"
            else:
                status = "mismatch"
            fields.append(
                {
                    "field": name,
                    "compiler": left,
                    "runtime": right,
                    "status": status,
                    "compiler_present": compiler_present,
                    "runtime_present": runtime_present,
                    **(
                        {"evidence_binding": evidence_links[name]} if name in evidence_links else {}
                    ),
                    **({"detail": notes[name]} if name in notes else {}),
                }
            )
        self.rows.append(
            {
                "binding": pin,
                "compiler": {
                    "origin": "eva_workflow_sdk.authoring.fixture_registry/acr-registry.json",
                    "artifact_digest": locked_digest,
                    "artifact": original,
                },
                "runtime": identities,
                "fields": fields,
            }
        )

    def reads(self, case: AdmittedCase, corpus: Corpus) -> None:
        request = case.request
        reads = (
            (broker.GET_ACR, case.observation, "acr_id", request.acr_id),
            (
                broker.OPEN_PRICE_CHANGE,
                case.change_observation,
                "agreement_id",
                request.agreement_id,
            ),
        )
        for pin, observation, field, value in reads:
            descriptor = asdict(broker.REGISTERED_PRODUCTS[pin])
            digest_observed = observation.product_digest
            if digest_observed != "sha256:" + digest(descriptor):
                raise ValueError("Executed product digest differs from its registered descriptor.")
            identities = {
                "descriptor_digest": digest_observed,
                "descriptor": descriptor,
                "files": _files(DESCRIPTORS, BROKER),
            }
            # The registry stores exit names as object keys. The broker descriptor
            # stores ordered pairs, and admission uses the pairs as a set of exits.
            raw_exits = [list(pair) for pair in descriptor["exits"]]
            expected_exits = dict(descriptor["exits"])
            exit_representation = (
                {"exits": (expected_exits, raw_exits)}
                if len(expected_exits) == len(raw_exits)
                else {}
            )
            product_definition = read_json(self.registry.artifacts[self.lock[pin]])["definition"]
            product_fields = {
                **descriptor,
                "run_as": list(descriptor["run_as"]),
                "policy": descriptor["policy_binding"],
                "exits": raw_exits,
            }
            self.add(
                pin,
                product_fields,
                identities,
                compiler_overrides={
                    "product": pin,
                    "schema_version": self.compiled.declaration["schema_version"],
                },
                representation=exit_representation,
                references=(
                    "policy",
                    "population",
                    "adapter",
                    "freshness",
                    "parameter_contract",
                    "projection_schema",
                    "product",
                    "schema_version",
                    "owner",
                ),
                evidence_links={
                    name: product_definition[name]
                    for name in ("parameter_contract", "projection_schema", "freshness")
                },
                notes={
                    "exits": "Named projection mappings only. Fixture metadata does not execute the exits.",
                    "policy": "The broker carries the label. The authored safeguards artifact has its own lock.",
                },
            )
            parameter_match = observation.intent.parameter_digest == "sha256:" + digest(
                {field: value}
            )
            parent_bound = observation.inputs == (case.observation.handle,)
            binding = None
            if parameter_match and pin == broker.GET_ACR and not observation.inputs:
                binding = "admitted-input:acr_id"
            elif parameter_match and pin == broker.OPEN_PRICE_CHANGE and parent_bound:
                binding = "sealed-request:agreement_id"
            source = broker.CorpusFixtureSource(
                corpus,
                [
                    broker.FixtureCaseBinding(
                        request.acr_id, observation.intent.scope, request.edition
                    )
                ],
            )
            query = broker.FixtureQuery(
                pin, {field: value}, observation.intent.scope, request.edition
            )
            extra_query = broker.FixtureQuery(
                pin,
                {field: value, "extra": "unexpected"},
                observation.intent.scope,
                request.edition,
            )
            closed_parameters = source.authorize(query) and not source.authorize(extra_query)
            self.add(
                product_definition["parameter_contract"],
                {"binding": binding, "closed": closed_parameters, "parameter_names": [field]},
                {
                    **identities,
                    "execution": "Broker read intent parameter digest and input receipt chain",
                    "probe": {
                        "exact_parameter_digest_matched": parameter_match,
                        "has_parent": bool(observation.inputs),
                        "observed_parameter_value_type": type(value).__name__,
                    },
                },
                compiler_overrides={
                    "parameter_names": sorted(
                        read_json(
                            self.registry.artifacts[
                                self.lock[product_definition["parameter_contract"]]
                            ]
                        )["definition"]["fields"]
                    ),
                },
                notes={
                    "parameter_names": "Parameter names only. Type constraints are separate.",
                    "fields": (
                        "Compiler logical types. The broker constructs a string from the admitted "
                        "request or verified receipt. Logical type equivalence is unverified."
                    ),
                },
            )
            projected = observation.projection
            projection_fields: dict[str, Any] = {
                "fields": sorted(projected),
                "closed": broker.FixtureReadBroker._projection(
                    broker.FixtureQuery(
                        pin, {field: value}, observation.intent.scope, request.edition
                    ),
                    {**projected, "extra": True},
                )
                is None,
            }
            if pin == broker.GET_ACR:
                for key in ("lines", "attachments"):
                    projection_fields["max_" + key] = _request_limit(projected, key)
            else:
                projection_fields["complete_population_required"] = observation.complete
            projection_pin = product_definition["projection_schema"]
            definition = read_json(self.registry.artifacts[self.lock[projection_pin]])["definition"]
            self.add(
                projection_pin,
                projection_fields,
                {
                    **identities,
                    "files": _files(BROKER, CONTRACTS),
                    "execution": "Projection from a broker receipt and closed-validation probes",
                },
                representation={"fields": (definition["fields"], sorted(definition["fields"]))},
                notes={
                    "complete_population_required": (
                        "The accepted receipt is complete. The broker also rejects partial source "
                        "responses before creating a receipt."
                    )
                },
            )

    def prompts(self, result: Evaluated, context: ObservationContext, case: AdmittedCase) -> None:
        # The evaluator emits one aggregate gateway config from its last case.
        # Compare the matching projection and verify the case's observation digests.
        actual = result.metadata["gateway"]
        evidence = result.case_evidence[-1]
        projection = case.projection.to_wire()
        if (
            evidence["case_id"] != case.case_id
            or evidence["input_digest"] != content_digest(projection)
            or any(
                evidence[field] != actual[field]
                for field in ("prompt_digest", "schema_digest", "config_digest")
            )
        ):
            raise ValueError("Extraction evidence does not match the designated case.")

        self.add(
            "acr-extract@3",
            {
                "model": actual["served_model"],
                "output_schema": actual["schema"],
                "allowed_fields": sorted(projection),
                "observed_pin": actual["prompt"],
            },
            {
                "files": _files(
                    ADAPTER, OBSERVATIONS, CONTRACTS, RUN, "qualification/m1/gateway.py"
                ),
                "config": actual,
                "case_id": case.case_id,
                "input_digest": evidence["input_digest"],
                "execution": (
                    "Final case of the qualification cohort. The projection and gateway metadata "
                    "are checked against the same extraction observation."
                ),
            },
            compiler_overrides={"observed_pin": "acr-extract@3"},
            references=("observed_pin", "model", "output_schema"),
            evidence_links={"output_schema": "acr-line-facts@1"},
            notes={
                "allowed_fields": "The registry names eligible attachment fields. The fixture receives normalized attachment text strings under attachments.",
                "instruction": "The runtime parser implements proposal precedence in code and publishes observation metadata.",
            },
        )
        line = {"item": "X", "price": "1.00", "currency": "USD"}
        facts: dict[str, object] = {"agreement_id": "A", "lines": [line]}
        self.add(
            "acr-line-facts@1",
            {
                "agreement_id_min_length": 1
                if _accepts(LineFacts.from_wire, facts)
                and not _accepts(LineFacts.from_wire, {**facts, "agreement_id": ""})
                else None,
                "closed": not _accepts(LineFacts.from_wire, {**facts, "extra": True})
                and not _accepts(LineFacts.from_wire, {**facts, "lines": [line | {"extra": True}]}),
                "coerce": _accepts(LineFacts.from_wire, {**facts, "lines": [line | {"price": 1}]}),
                "currency_pattern": _line_currency_pattern(),
                "max_lines": _line_limit(facts, line),
                "line_author_fields": {name: type(value).__name__ for name, value in line.items()},
            },
            {"files": _files(CONTRACTS, OBSERVATIONS), "schema_digest": actual["schema_digest"]},
            notes={
                "line_author_fields": "Field names and fixture wire scalar types. Other constraints are separate."
            },
        )
        for prompt in ("acr-summary@1", "acr-return@1"):
            self.draft(prompt, context)

    def draft(self, prompt: DraftPrompt, context: ObservationContext) -> None:
        inputs = DraftInput(verified_count=1, review_count=2)
        rendered, observation = run_observed_draft(context, prompt, inputs, policy_permits=True)
        fallback = render_draft(prompt, inputs, DraftReply("model_refused"), policy_permits=True)
        meta = _observation_metadata(observation)
        self.add(
            prompt,
            {
                "model": observation.served_model,
                "allowed_fields": sorted(asdict(inputs)),
                "fallback_renderer": fallback.template,
                "output_schema": observation.schema_pin,
            },
            {
                "files": _files(DRAFTS, OBSERVATIONS, "qualification/m1/preview.py"),
                "config": meta,
                "execution": (
                    "Standalone draft observation probe. The qualification preview also uses the summary candidate."
                    if prompt == "acr-summary@1"
                    else "Standalone draft observation probe. The qualification run has no durable return branch."
                ),
                "candidate_origin": rendered.origin,
            },
            references=("model", "fallback_renderer"),
            evidence_links={"fallback_renderer": prompt.replace("@", "-template@")},
            notes={
                "allowed_fields": "Fixture counts are projected from findings. The registry does not define this transformation.",
                "output_schema": "The fixture validates a text candidate. It produces no protected draft reference.",
            },
        )
        self.add(
            prompt.replace("@", "-template@"),
            {"template": fallback.text},
            {
                "files": _files(DRAFTS),
                "runtime_template_pin": fallback.template,
                "execution": "render_draft with a refusal, policy permits",
                "inputs": asdict(inputs),
                "origin": fallback.origin,
            },
            notes={
                "template": "Literal registry template versus actual fallback text for the displayed counts."
            },
        )


def _request_limit(projected: dict[str, Any], key: str) -> int | None:
    specimens: dict[str, dict[str, object]] = {
        "lines": {
            "line_id": "L",
            "item": "Item",
            "currency": "USD",
            "requested_price": "1",
            "reference_price": None,
            "category": "supply",
        },
        "attachments": {"artifact_ref": "DOC", "kind": "text", "source_version": "V1"},
    }
    specimen = specimens[key]
    identity = "line_id" if key == "lines" else "artifact_ref"
    ceiling = 100 if key == "lines" else 20
    rows = [specimen | {identity: f"A{i}"} for i in range(ceiling + 1)]
    if _accepts(Request.from_wire, {**projected, key: rows[:-1]}) and not _accepts(
        Request.from_wire, {**projected, key: rows}
    ):
        return ceiling
    return None


def _line_currency_pattern() -> str:
    from studio_lab.m1_fixtures.contracts import _CURRENCY

    return "^" + _CURRENCY.pattern + "$"


def _line_limit(facts: dict[str, object], line: dict[str, str]) -> int | None:
    if _accepts(LineFacts.from_wire, {**facts, "lines": [line] * 100}) and not _accepts(
        LineFacts.from_wire, {**facts, "lines": [line] * 101}
    ):
        return 100
    return None


def compare() -> dict[str, Any]:
    report = _Report()
    manifest, fixture_id = execution_identity(report.compiled)
    corpus = build_corpus()
    case = read_corpus(corpus, fixture_id)[-1]
    report.reads(case, corpus)
    result = evaluate(corpus, fixture_id)
    context = ObservationContext(
        "binding-probe",
        fixture_id.removeprefix("sha256:"),
        "draft-probe",
        (ProjectedReceipt("findings-probe", ("/verified_count", "/review_count")),),
        broker.FIXTURE_NOW,
        broker.FIXTURE_NOW,
    )
    report.prompts(result, context, case)
    report.add(
        "acr-source-hour@1",
        {
            "max_age_seconds": int(FRESHNESS.total_seconds()),
            "complete": case.observation.complete,
        },
        {
            "files": _files(BROKER, DESCRIPTORS),
            "execution": "Read freshness constant and successful receipt",
        },
    )
    report.add(
        report.compiled.declaration["rules"],
        {
            "output": "provisional-disposition-route-pair",
        },
        {
            "files": _files("qualification/m1/screen.py", "qualification/m1/predictions.py", RUN),
            "execution": (
                "case_prediction invokes the screening function with request, changes, "
                "extraction value and projection.attachments as normalized_documents."
            ),
            "screen_parameters": {
                parameter.name: parameter.kind.name
                for parameter in signature(screen.preview_disposition).parameters.values()
            },
            "documented_scope": getdoc(screen),
        },
        notes={
            "authority": "The runtime module documents an unsigned fixture scope. An authority binding is unverified.",
            "inputs": (
                "The Python call takes projected values and normalized attachment text. "
                "No runtime rule-input receipt binds those values to the compiler's ordered step handles."
            ),
            "evaluates": "The registry lists broad checks. The provisional screen adds category, division, reference and pricing branches. The lock provides no executable rule or threshold values to compare.",
            "output": "The scoreable pair is not a protected findings reference.",
        },
    )
    key, key_digest = scorecard.ProvisionalKey.load()
    key_path = scorecard.ORACLE.relative_to(ROOT).as_posix()
    report.add(
        report.compiled.declaration["tests"],
        {
            "alias": key_path,
            "eligibility": "mechanics-only",
            "fixture_label_policy": "independent-harness-only",
            "suite": key.suite,
        },
        {
            "artifact_digest": "sha256:" + key_digest,
            "origin": key_path,
            "approval": key.approval,
            "files": _files(SCORE, RUN, "qualification/m1/gateway.py"),
            "execution": "The Python scorer loads a separate provisional JSON key; the isolated extractor stage excludes the key.",
        },
        compiler_overrides={"suite": report.compiled.declaration["tests"]},
        references=("suite",),
        evidence_links={"suite": "acr-scorer@1", "scorer": "acr-scorer@1"},
        notes={
            "alias": "The pinned registry stores a CSV alias, while the evaluator opens a versioned JSON fixture.",
            "suite": "The label agrees; the underlying artifact and approval remain separate.",
        },
    )
    scored = scorecard.score(key, result.values)
    report.add(
        "acr-scorer@1",
        {
            "exact_route_outcome_cases": scorecard.SUITE_SIZE,
            "minimum_extraction_matches": scorecard.EXTRACTION_MINIMUM,
            "mode": "external-harness",
        },
        {
            "files": _files(SCORE, RUN),
            "execution": "Provisional scorer over the evaluated cohort",
            "cohort_size": scorecard.SUITE_SIZE,
            "route_matches": scored.routing_passed,
            "extraction_matches": scored.extraction_passed,
            "passes_provisional_thresholds": scored.passes_provisional_thresholds,
        },
        notes={
            "critical_denials": "The route and extraction score does not implement an all-critical-denials gate."
        },
    )
    covered = {row["binding"] for row in report.rows}
    missing = sorted(report.lock.keys() - covered)
    return {
        "scope": "local-synthetic-binding-comparison",
        "release_equivalence": "unqualified",
        "compiler": {
            "fixture_build_digest": report.compiled.artifact_digest,
            "registry_digest": report.registry.snapshot_digest,
        },
        "runtime": {"fixture_execution_identity": fixture_id, "manifest": manifest},
        "counts": dict(
            sorted(
                Counter(field["status"] for row in report.rows for field in row["fields"]).items()
            )
        ),
        "comparisons": report.rows,
        "uncovered_compiler_pins": [
            {"pin": pin, "artifact_digest": report.lock[pin]} for pin in missing
        ],
    }
