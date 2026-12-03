"""Resolve the local ACR profile and compile its certified static graph."""

import json
from dataclasses import dataclass, replace
from datetime import datetime
from typing import Any, cast

from ._canonical import (
    MAX_DECLARATION_BYTES,
    AuthoringError,
    canonical_json,
    read_json,
    source_digest,
)
from ._fixture_pins import LOCAL_ENVIRONMENT, LOCAL_WORKFLOW_ID
from ._python import AcrPython
from ._registry import DIGEST, FixtureRegistry, fixture_time, load_local_registry

MAX_SOURCE_BYTES = 64 * 1024


@dataclass(frozen=True)
class BuildRequest:
    """Caller-supplied selection from a verified, locally pinned fixture snapshot."""

    source_digest: str
    workflow_id: str
    environment: str
    profile: str
    profile_digest: str
    schema_version: str = "0.1"
    authoring: str = "python"


@dataclass(frozen=True)
class BuildResult:
    """Immutable byte identities and detached simulated review status."""

    declaration_bytes: bytes
    behavior_bytes: bytes
    policy_bindings_bytes: bytes
    source_digest: str
    source_attestation_ref: str | None

    @property
    def declaration(self) -> dict[str, Any]:
        return cast(dict[str, Any], json.loads(self.declaration_bytes))

    @property
    def ordered_steps(self) -> list[dict[str, Any]]:
        return cast(list[dict[str, Any]], json.loads(self.behavior_bytes))

    @property
    def lock(self) -> dict[str, str]:
        return cast(dict[str, str], json.loads(self.policy_bindings_bytes)["lock"])

    @property
    def declaration_digest(self) -> str:
        return source_digest(self.declaration_bytes)

    @property
    def behavior_digest(self) -> str:
        return source_digest(self.behavior_bytes)

    @property
    def policy_bindings_digest(self) -> str:
        return source_digest(self.policy_bindings_bytes)

    @property
    def artifact_digest(self) -> str:
        return source_digest(canonical_json(_build_material(self)))

    @property
    def fixture_build_verified(self) -> bool:
        return self.source_attestation_ref is not None

    def to_dict(self) -> dict[str, Any]:
        return {
            **_build_material(self),
            "artifact_digest": self.artifact_digest,
            "declaration": self.declaration,
            "ordered_steps": self.ordered_steps,
            "lock": self.lock,
            "source_attestation_ref": self.source_attestation_ref,
            "fixture_build_verified": self.fixture_build_verified,
            "authority": "synthetic-fixture-only",
        }


def _build_material(result: BuildResult) -> dict[str, str]:
    return {
        "schema_version": "0.1",
        "authoring": "python",
        "source_digest": result.source_digest,
        "declaration_digest": result.declaration_digest,
        "behavior_digest": result.behavior_digest,
        "policy_bindings_digest": result.policy_bindings_digest,
    }


@dataclass(frozen=True)
class _ResolvedProfile:
    artifacts: dict[str, dict[str, Any]]
    policy_bindings: dict[str, Any]
    profile_pin: str

    @property
    def profile(self) -> dict[str, Any]:
        return self.get(self.profile_pin, "profile")

    def get(self, pin: str, kind: str) -> dict[str, Any]:
        artifact = self.artifacts.get(pin)
        if artifact is None or artifact["kind"] != kind:
            raise AuthoringError(
                "profile_mismatch", f"The profile does not bind the required {kind} registration."
            )
        return cast(dict[str, Any], artifact["definition"])


def _resolve_profile(
    request: BuildRequest, registry: FixtureRegistry, at: datetime
) -> _ResolvedProfile:
    profile_artifact, decisions = registry.resolve(
        request.profile, request.profile_digest, request.workflow_id, request.environment, at
    )
    profile = profile_artifact["definition"]
    if (
        profile_artifact["kind"] != "profile"
        or profile["workflow_id"] != request.workflow_id
        or profile["environment"] != request.environment
        or profile["authoring"] != request.authoring
    ):
        raise AuthoringError(
            "profile_mismatch", "The build context differs from the certified profile."
        )
    lock = {**profile["dependency_lock"], request.profile: request.profile_digest}
    artifacts = {request.profile: profile_artifact}
    all_decisions = {request.profile: decisions}
    pending = list(profile_artifact["dependencies"])
    while pending:
        pin = pending.pop()
        if pin in artifacts:
            continue
        if pin not in lock:
            raise AuthoringError("pin_unresolved", f"The dependency lock omits {pin}.")
        artifact, decisions = registry.resolve(
            pin, lock[pin], request.workflow_id, request.environment, at
        )
        artifacts[pin] = artifact
        all_decisions[pin] = decisions
        pending.extend(artifact["dependencies"])
    if artifacts.keys() != lock.keys():
        raise AuthoringError(
            "profile_mismatch",
            "The dependency lock does not match the certified profile inventory.",
        )
    return _ResolvedProfile(
        artifacts,
        {"profile": request.profile, "lock": lock, "authority_decisions": all_decisions},
        request.profile,
    )


def _resolve_declaration(parsed: dict[str, Any], resolved: _ResolvedProfile) -> dict[str, Any]:
    profile = resolved.profile
    shape = resolved.get(profile["shape"], "shape")
    classes = resolved.get(profile["classes"], "class-policy")["class_order"]
    authorized_projections = {
        exit_pin: resolved.get(exit_pin, "exit")["projection"] for exit_pin in profile["exits"]
    }
    if shape["exits"] != authorized_projections:
        raise AuthoringError("exit_denied", "Named exit grants differ from the certified shape.")
    owner = resolved.get(profile["owner_registration"], "owner-role")["role"]
    if parsed["owner"] != owner:
        raise AuthoringError(
            "profile_mismatch", "The submitted workflow owner is outside the certified profile."
        )
    environment = resolved.get(profile["environment"], "environment")
    slots = {slot["product"]: slot for slot in profile["slots"].values()}
    reads = []
    for pin in parsed["reads"]:
        product = resolved.get(pin, "product")
        slot = slots[pin]
        mode = slot["run_as"]
        parameters = resolved.get(product["parameter_contract"], "parameter-schema")
        resolved.get(product["projection_schema"], "product-projection")
        if not parameters["closed"] or parameters["fields"].keys() != slot["parameters"].keys():
            raise AuthoringError(
                "unbound_parameter", "Product parameter registration differs from its bound slot."
            )
        if (
            mode != "agent"
            or mode not in product["run_as"]
            or product["exits"] != authorized_projections
            or product["adapter"] not in environment["adapters"]
            or product["policy"] != profile["safeguards"]
            or product["data_class"] != slot["data_class"]
        ):
            raise AuthoringError(
                "policy_conflict", "Product registration differs from its authorized profile scope."
            )
        reads.append({"product": pin, "data_class": product["data_class"], "run_as": mode})
    class_join = max(
        [*(record["data_class"] for record in reads), shape["derived_class"]], key=classes.index
    )
    if parsed["data_class"] != class_join:
        raise AuthoringError(
            "class_mismatch", "The declared class does not match the pinned class join."
        )
    for pin in parsed["prompts"]:
        prompt = resolved.get(pin, "prompt")
        allowed = shape["prompt_contracts"].get(pin)
        if (
            allowed is None
            or prompt["purpose"] != allowed["purpose"]
            or prompt["output_schema"] != allowed["output_schema"]
        ):
            raise AuthoringError(
                "schema_pin_mismatch", "A prompt contract differs from the certified shape."
            )
    return {
        **parsed,
        "reads": reads,
        "schema_version": "0.1",
        "environment": profile["environment"],
        "shape": profile["shape"],
        "inputs": resolved.get(profile["input_schema"], "input-schema"),
        "trigger": resolved.get(profile["trigger"], "trigger"),
        "exits": sorted(authorized_projections),
    }


def compile_acr(
    source: bytes,
    request: BuildRequest,
    *,
    registry: FixtureRegistry | None = None,
    at: datetime | None = None,
) -> BuildResult:
    """Verify the fixture inputs and compile author Python into declaration and step graph."""

    if request.schema_version != "0.1" or request.authoring != "python":
        raise AuthoringError("invalid_build_request", "Use the Python authoring contract 0.1.")
    if not request.profile or not request.profile_digest:
        raise AuthoringError("profile_missing", "An explicit profile pin and digest are required.")
    if not isinstance(source, bytes) or not source or len(source) > MAX_SOURCE_BYTES:
        raise AuthoringError(
            "unsupported_syntax", "Author source must be nonempty UTF-8 within 64 KiB."
        )
    if (
        not isinstance(request.source_digest, str)
        or DIGEST.fullmatch(request.source_digest) is None
        or source_digest(source) != request.source_digest
    ):
        raise AuthoringError(
            "source_digest_mismatch", "The bytes differ from the submitted source digest."
        )
    try:
        decoded = source.decode("utf-8", errors="strict")
    except UnicodeError as exc:
        raise AuthoringError("unsupported_syntax", "Author source must be strict UTF-8.") from exc

    if request.workflow_id != LOCAL_WORKFLOW_ID or request.environment != LOCAL_ENVIRONMENT:
        raise AuthoringError("profile_mismatch", "Use the certified workflow and environment.")
    registry = registry if registry is not None else load_local_registry()
    instant = fixture_time(at)
    resolved = _resolve_profile(request, registry, instant)
    profile = resolved.profile
    schema = resolved.get(profile["output_schema"], "output-schema")
    parsed, steps = AcrPython(decoded, profile, schema).lower()
    certified = resolved.get(profile["behavior"], "behavior")["ordered_steps"]
    if steps != certified:
        raise AuthoringError(
            "invalid_shape_topology",
            "Ordered data bindings or branch exits differ from the certified graph.",
        )
    declaration = _resolve_declaration(parsed, resolved)
    result = BuildResult(
        canonical_json(declaration),
        canonical_json(steps),
        canonical_json(resolved.policy_bindings),
        request.source_digest,
        None,
    )
    review_ref = registry.source_review(
        _build_material(result), request.workflow_id, request.environment, instant
    )
    return replace(result, source_attestation_ref=review_ref)


def validate_acr_declaration(raw: bytes, compiled: BuildResult) -> bytes:
    """Verify direct wire input against the closed ACR declaration and canonical set order."""

    if not isinstance(raw, bytes) or len(raw) > MAX_DECLARATION_BYTES:
        raise AuthoringError("invalid_declaration", "The declaration must fit within 64 KiB.")
    try:
        value = read_json(raw)
    except (ValueError, RecursionError) as exc:
        raise AuthoringError(
            "invalid_declaration", "The declaration must be strict, duplicate-free JSON."
        ) from exc
    if not isinstance(value, dict):
        raise AuthoringError("invalid_declaration", "Expected a declaration object.")
    if value.get("schema_version") != "0.1":
        raise AuthoringError("unsupported_version", "Use declaration schema version 0.1.")
    if canonical_json(value) != compiled.declaration_bytes:
        raise AuthoringError(
            "invalid_declaration",
            "The wire declaration does not match the certified ACR declaration and set order.",
        )
    return compiled.declaration_bytes
