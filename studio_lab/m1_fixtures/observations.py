"""Trusted synthetic gateway observation binding for closed fixture inputs."""

import re
from dataclasses import asdict, dataclass
from datetime import datetime, timedelta

from .adapter import (
    EXTRACTION_PROMPT,
    EXTRACTION_SCHEMA,
    SCRIPTED_MODEL,
    ExtractResult,
    scripted_extract,
)
from .contracts import ExtractionInput, content_digest
from .drafts import DraftInput, DraftPrompt, DraftRender, render_draft, scripted_draft

_DIGEST = re.compile(r"[a-f0-9]{64}")
_REF = re.compile(r"[A-Za-z0-9][A-Za-z0-9_.-]{0,127}")
_PATH = re.compile(r"/(?:[a-z_]+|0|[1-9][0-9]*)(?:/(?:[a-z_]+|0|[1-9][0-9]*))*")

# Canonical definitions of the synthetic extraction prompt, schema and gateway config.
_EXTRACT_PROMPT_DIGEST = content_digest(
    {
        "pin": EXTRACTION_PROMPT,
        "purpose": "Extract the admitted agreement identifier and proposed item, price and currency.",
        "inputs": ["agreement_id", "lines", "attachments"],
        "source_precedence": "document_proposals_else_request_lines",
    }
)
_EXTRACT_SCHEMA_DIGEST = content_digest(
    {
        "pin": EXTRACTION_SCHEMA,
        "fields": {"agreement_id": "bounded_fixture_id", "lines": "closed_line_list_0_to_100"},
        "line_fields": {
            "item": "bounded_text",
            "price": "decimal_string",
            "currency": "uppercase_3",
        },
    }
)
_EXTRACT_CONFIG_DIGEST = content_digest(
    {
        "model": SCRIPTED_MODEL,
        "adapter": "normalized-proposal-parser@1",
        "pricing": None,
        "usage": "unavailable_disconnected_fixture",
    }
)
_DRAFT_SCHEMA = "acr-draft-text@1"
_DRAFT_SCHEMA_DIGEST = content_digest({"pin": _DRAFT_SCHEMA, "fields": {"text": "closed_text"}})
_DRAFT_PROMPT_DIGESTS = {
    pin: content_digest(
        {
            "pin": pin,
            "purpose": purpose,
            "inputs": ["verified_count", "review_count"],
        }
    )
    for pin, purpose in (
        ("acr-summary@1", "Summarize review counts for the designated reviewer."),
        ("acr-return@1", "Prepare a protected return draft from review counts."),
    )
}
_DRAFT_CONFIG_DIGEST = content_digest(
    {
        "model": SCRIPTED_MODEL,
        "adapter": "bounded-count-draft@1",
        "pricing": None,
        "usage": "unavailable_disconnected_fixture",
    }
)


@dataclass(frozen=True, slots=True)
class ProjectedReceipt:
    receipt_ref: str
    field_paths: tuple[str, ...]

    def __post_init__(self) -> None:
        if (
            not _REF.fullmatch(self.receipt_ref)
            or not self.field_paths
            or len(set(self.field_paths)) != len(self.field_paths)
            or not all(_PATH.fullmatch(field) for field in self.field_paths)
        ):
            raise ValueError("fixture_receipt_fields")


@dataclass(frozen=True, slots=True)
class ObservationContext:
    run_ref: str
    release_digest: str
    request_ref: str
    inputs: tuple[ProjectedReceipt, ...]
    started_at: datetime
    completed_at: datetime

    def __post_init__(self) -> None:
        if (
            not _REF.fullmatch(self.run_ref)
            or not _REF.fullmatch(self.request_ref)
            or not _DIGEST.fullmatch(self.release_digest)
            or not self.inputs
            or len({receipt.receipt_ref for receipt in self.inputs}) != len(self.inputs)
            or self.started_at.utcoffset() != timedelta(0)
            or self.completed_at.utcoffset() != timedelta(0)
            or self.completed_at < self.started_at
        ):
            raise ValueError("fixture_observation_context")


@dataclass(frozen=True, slots=True)
class ModelObservation:
    binding: ObservationContext
    requested_model: str
    served_model: str | None
    prompt_pin: str
    prompt_digest: str
    schema_pin: str
    schema_digest: str
    config_digest: str
    input_digest: str
    output_digest: str | None
    disposition: str
    usage_unavailable_reason: str


def run_observed_extraction(
    context: ObservationContext, projection: ExtractionInput
) -> tuple[ExtractResult, ModelObservation]:
    """Bind the actual scripted reply to already-authorized evidence references."""
    result = scripted_extract(projection)
    return result, bind_extraction_observation(context, result)


def bind_extraction_observation(
    context: ObservationContext, result: ExtractResult
) -> ModelObservation:
    """Bind the already verified reply, including one returned by the isolated adapter."""
    return ModelObservation(
        binding=context,
        requested_model=SCRIPTED_MODEL,
        served_model=SCRIPTED_MODEL,
        prompt_pin=EXTRACTION_PROMPT,
        prompt_digest=_EXTRACT_PROMPT_DIGEST,
        schema_pin=EXTRACTION_SCHEMA,
        schema_digest=_EXTRACT_SCHEMA_DIGEST,
        config_digest=_EXTRACT_CONFIG_DIGEST,
        input_digest=result.input_digest,
        output_digest=result.output_digest,
        disposition=result.issue or "candidate",
        usage_unavailable_reason="disconnected_fixture_no_provider_metering",
    )


def run_observed_draft(
    context: ObservationContext,
    prompt: DraftPrompt,
    findings: DraftInput,
    *,
    policy_permits: bool,
) -> tuple[DraftRender, ModelObservation]:
    """Record raw candidate provenance separately from the authorized rendered text."""
    if policy_permits is True:
        reply = scripted_draft(prompt, findings)
        output_digest = content_digest(reply.candidate)
        render = render_draft(prompt, findings, reply, policy_permits=True)
    else:
        output_digest = None
        render = DraftRender(None, None, None, "policy_filter_held")
    observation = ModelObservation(
        binding=context,
        requested_model=SCRIPTED_MODEL,
        served_model=SCRIPTED_MODEL if output_digest else None,
        prompt_pin=prompt,
        prompt_digest=_DRAFT_PROMPT_DIGESTS[prompt],
        schema_pin=_DRAFT_SCHEMA,
        schema_digest=_DRAFT_SCHEMA_DIGEST,
        config_digest=_DRAFT_CONFIG_DIGEST,
        input_digest=content_digest(asdict(findings)),
        output_digest=output_digest,
        disposition=render.reason or "candidate",
        usage_unavailable_reason="disconnected_fixture_no_provider_metering",
    )
    return render, observation
