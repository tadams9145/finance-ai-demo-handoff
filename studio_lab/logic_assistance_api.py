"""Author-only proposal previews and tests. These routes never publish, save or dispatch."""

from typing import Annotated, Any, Literal

from eva_workflow_sdk.contracts import Extension
from fastapi import FastAPI
from pydantic import Field

from . import custom_logic, logic_assistance, logic_extensions
from .contracts import Denied, Name, Wire, digest, encoded


class ImportProposal(Wire):
    definition: dict[str, Any]
    format: Literal["csv_table", "json_table", "spreadsheet_formula"]
    source: Annotated[str, Field(min_length=1, max_length=65536)]
    mapping: dict[str, Any]


class OfflineProposal(Wire):
    definition: dict[str, Any]
    provider: Literal["offline-fixture/1"]
    instruction: Annotated[str, Field(min_length=1, max_length=2000)]
    clause_id: Name


class TestProposal(Wire):
    definition: dict[str, Any]


class CompareProposal(TestProposal):
    digest: custom_logic.HexDigest
    cases: Annotated[list[dict[str, Any]], Field(max_length=100)]


class ProposalComparison(Wire):
    digest: custom_logic.HexDigest
    cases_digest: custom_logic.HexDigest
    batch: custom_logic.LogicTestReport


class ProposalIssue(Wire):
    code: str
    message: str


class ProposalReport(Wire):
    base_digest: custom_logic.HexDigest
    source_digest: custom_logic.HexDigest
    status: Literal["ready", "needs_mapping", "unsupported", "conflict"]
    diagnostics: list[ProposalIssue]
    questions: list[str]
    proposal: dict[str, Any] | None
    summary: str
    provider: str | None


def register(app: FastAPI, team_dependency: Any) -> None:
    @app.post("/api/logic/assistance/import", response_model=ProposalReport)
    def preview(body: ImportProposal, team: team_dependency) -> dict[str, Any]:
        try:
            return logic_assistance.import_candidate(
                body.definition, body.format, body.source, body.mapping
            )
        except ValueError:
            raise Denied(
                "request_too_large", "Reduce the source or base definition size.", 413
            ) from None

    @app.post("/api/logic/assistance/propose", response_model=ProposalReport)
    def propose(body: OfflineProposal, team: team_dependency) -> dict[str, Any]:
        try:
            return logic_assistance.OfflineProvider().propose(
                body.definition, body.instruction, body.clause_id
            )
        except ValueError:
            raise Denied(
                "request_too_large", "Reduce the source or base definition size.", 413
            ) from None

    @app.post("/api/logic/assistance/test", response_model=custom_logic.LogicTestReport)
    def test(body: TestProposal, team: team_dependency) -> dict[str, Any]:
        custom_logic.require_size(body.definition, 256 * 1024)
        custom_logic._validate(body.definition)
        return custom_logic.bound_test_response(custom_logic._batch(body.definition, None))

    @app.post("/api/logic/assistance/compare", response_model=ProposalComparison)
    def compare(body: CompareProposal, team: team_dependency) -> dict[str, Any]:
        custom_logic._validate(body.definition)
        actual = digest(body.definition)
        if actual != body.digest:
            raise Denied(
                "integrity_mismatch", "The comparison digest must match the exact definition.", 409
            )
        batch = custom_logic._batch(body.definition, body.cases, compare_existing=True)
        envelope = {"digest": actual, "cases_digest": digest(body.cases), "batch": {}}
        # Exclude the two braces of the placeholder batch already counted by the batch limit.
        overhead = len(encoded(envelope).encode("utf-8")) - 2
        envelope["batch"] = custom_logic.bound_test_response(
            batch, maximum=2 * 1024 * 1024 - overhead
        )
        return envelope

    @app.get("/api/logic/extensions", response_model=list[Extension])
    def extensions(team: team_dependency) -> list[dict[str, Any]]:
        return logic_extensions.catalog()
