"""Resolve the disconnected fixture snapshot and its simulated authority decisions."""

import hmac
import re
from dataclasses import dataclass
from datetime import UTC, datetime
from importlib.resources import files
from typing import Any

from ._canonical import AuthoringError, canonical_json, read_json, source_digest
from ._fixture_pins import LOCAL_REGISTRY_DIGEST

PIN = re.compile(r"[a-z][a-z0-9._-]*@[1-9][0-9]*")
DIGEST = re.compile(r"sha256:[a-f0-9]{64}")

# Intentionally public deterministic test keys. No connected verifier trusts these issuers.
_ISSUERS = {
    "synthetic-registration-reviewer": (
        "registration",
        b"acr fixture independent registration review v1",
    ),
    "synthetic-consumer-reviewer": ("consumer", b"acr fixture scoped consumer review v1"),
    "synthetic-build-reviewer": ("build", b"acr fixture external build review v1"),
}


@dataclass(frozen=True)
class FixtureRegistry:
    """Local trust input. Each pin names a unique registered artifact digest."""

    entries: dict[str, list[dict[str, Any]]]
    artifacts: dict[str, bytes]
    build_reviews: dict[str, dict[str, Any]]
    revoked: frozenset[str]
    snapshot_digest: str

    def _authorize(
        self,
        decision: dict[str, Any],
        kind: str,
        workflow_id: str,
        environment: str,
        at: datetime,
        subject: dict[str, Any],
    ) -> str:
        expected = {
            "ref",
            "issuer",
            "kind",
            "workflow_id",
            "environment",
            "valid_from",
            "valid_until",
            "subject",
            "signature",
        }
        if (
            not isinstance(decision, dict)
            or decision.keys() != expected
            or any(not isinstance(decision[field], str) for field in expected - {"subject"})
        ):
            raise AuthoringError(
                "attestation_invalid", "The fixture decision record is incomplete."
            )
        body = {key: value for key, value in decision.items() if key != "signature"}
        issuer = _ISSUERS.get(body["issuer"])
        if issuer is None or issuer[0] != kind or body["kind"] != kind:
            raise AuthoringError("attestation_invalid", "The fixture issuer is unauthorized.")
        try:
            body_bytes = canonical_json(body)
            recorded_signature = decision["signature"].encode("ascii", errors="strict")
        except (ValueError, RecursionError) as exc:
            raise AuthoringError(
                "attestation_invalid", "The fixture decision cannot be verified."
            ) from exc
        signature = b"hmac-sha256:" + hmac.digest(issuer[1], body_bytes, "sha256").hex().encode(
            "ascii"
        )
        if not hmac.compare_digest(recorded_signature, signature):
            raise AuthoringError("attestation_invalid", "The fixture signature did not verify.")
        if (
            body["workflow_id"] != workflow_id
            or body["environment"] != environment
            or body["subject"] != subject
        ):
            raise AuthoringError(
                "attestation_invalid", "The fixture decision scope does not match."
            )
        if body["ref"] in self.revoked:
            raise AuthoringError("attestation_revoked", "A required fixture decision was revoked.")
        try:
            valid_from = datetime.fromisoformat(body["valid_from"])
            valid_until = datetime.fromisoformat(body["valid_until"])
        except (TypeError, ValueError) as exc:
            raise AuthoringError(
                "attestation_invalid", "The fixture validity window is invalid."
            ) from exc
        if (
            valid_from.utcoffset() is None
            or valid_until.utcoffset() is None
            or valid_until <= valid_from
        ):
            raise AuthoringError("attestation_invalid", "The fixture validity window is invalid.")
        if at < valid_from or at >= valid_until:
            raise AuthoringError(
                "attestation_expired", "A required fixture decision is outside its validity window."
            )
        return source_digest(canonical_json(decision))

    def resolve(
        self,
        pin: str,
        expected_digest: str,
        workflow_id: str,
        environment: str,
        at: datetime,
    ) -> tuple[dict[str, Any], dict[str, str]]:
        if not isinstance(pin, str) or PIN.fullmatch(pin) is None:
            raise AuthoringError("pin_unresolved", "An immutable id@version is required.")
        records = self.entries.get(pin, [])
        if not isinstance(records, list) or len(records) != 1:
            raise AuthoringError(
                "pin_unresolved", f"Expected exactly one approved registration for {pin}."
            )
        entry = records[0]
        if not isinstance(entry, dict) or entry.keys() != {"digest", "registration", "consumer"}:
            raise AuthoringError("registry_invalid", "The fixture entry has an unknown shape.")
        digest = entry["digest"]
        if (
            not isinstance(digest, str)
            or DIGEST.fullmatch(digest) is None
            or digest != expected_digest
        ):
            raise AuthoringError("pin_digest_mismatch", f"The pinned digest differs for {pin}.")
        raw = self.artifacts.get(digest)
        if raw is None:
            raise AuthoringError("pin_unresolved", f"The artifact for {pin} is missing.")
        if not isinstance(raw, bytes) or source_digest(raw) != digest:
            raise AuthoringError("pin_digest_mismatch", f"The artifact bytes differ for {pin}.")
        try:
            artifact = read_json(raw)
        except (ValueError, RecursionError) as exc:
            raise AuthoringError("registry_invalid", f"The artifact for {pin} is invalid.") from exc
        if (
            canonical_json(artifact) != raw
            or not isinstance(artifact, dict)
            or artifact.keys() != {"schema_version", "pin", "kind", "dependencies", "definition"}
            or artifact["pin"] != pin
            or artifact["schema_version"] != "0.1"
        ):
            raise AuthoringError(
                "registry_invalid", f"The artifact for {pin} has an unknown shape."
            )
        decisions = {
            kind: self._authorize(
                entry[kind],
                kind,
                workflow_id,
                environment,
                at,
                {"pin": pin, "digest": digest},
            )
            for kind in ("registration", "consumer")
        }
        return artifact, decisions

    def source_review(
        self, material: dict[str, Any], workflow_id: str, environment: str, at: datetime
    ) -> str | None:
        decision = self.build_reviews.get(material["source_digest"])
        if decision is None:
            return None
        self._authorize(decision, "build", workflow_id, environment, at, material)
        return str(decision["ref"])


def load_local_registry() -> FixtureRegistry:
    """Read the independently packaged, byte-pinned synthetic registry resource."""

    try:
        raw = (
            files("eva_workflow_sdk.authoring.fixture_registry")
            .joinpath("acr-registry.json")
            .read_bytes()
        )
    except OSError as exc:
        raise AuthoringError("pin_unresolved", "The packaged fixture registry is missing.") from exc
    if source_digest(raw) != LOCAL_REGISTRY_DIGEST:
        raise AuthoringError(
            "pin_digest_mismatch",
            "The packaged fixture registry bytes differ from the pinned snapshot.",
        )
    data = read_json(raw)
    if data.keys() != {
        "schema_version",
        "authority",
        "entries",
        "artifacts",
        "build_reviews",
        "revoked",
    } or (data["schema_version"] != "0.1" or data["authority"] != "synthetic-fixture-only"):
        raise AuthoringError("registry_invalid", "The fixture registry has an unknown shape.")
    return FixtureRegistry(
        entries=data["entries"],
        artifacts={digest: value.encode("utf-8") for digest, value in data["artifacts"].items()},
        build_reviews=data["build_reviews"],
        revoked=frozenset(data["revoked"]),
        snapshot_digest=LOCAL_REGISTRY_DIGEST,
    )


def fixture_time(at: datetime | None) -> datetime:
    if at is None:
        return datetime.now(UTC)
    if at.utcoffset() is None:
        raise AuthoringError(
            "invalid_build_request", "A timezone-aware fixture instant is required."
        )
    return at.astimezone(UTC)
