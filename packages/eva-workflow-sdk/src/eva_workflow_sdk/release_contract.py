"""Data-only contracts for immutable published workflow releases."""

from datetime import datetime
from typing import Annotated, Any, Literal

from pydantic import Field, field_validator, model_validator
from typing_extensions import TypedDict

from .bundles import BundleContent, WorkflowBundle
from .contracts import Name, Operation, Wire, Workflow, digest, encoded, loads_document
from .logic_contract import (
    LOGIC_ARTIFACT_MAX_BYTES,
    LOGIC_MANIFEST_MAX_BYTES,
    EvaluatorVersion,
    LanguageVersion,
    ProfileVersion,
)
from .validation import validate

# A release can contain operations registered in separate 64 KiB requests.
# Canonical JSON can triple the UTF-8 representation of non-ASCII characters.
RELEASE_CONTRACT_MAX_BYTES = 5 * 1024 * 1024
ReleaseId = Annotated[str, Field(pattern=r"^rel_[a-f0-9]{24}$")]
ReleaseDigest = Annotated[str, Field(pattern=r"^[a-f0-9]{64}$")]
ReleaseVersion = Annotated[int, Field(ge=1)]
WireTimestamp = Annotated[
    str,
    Field(
        pattern=(
            r"^[0-9]{4}-[0-9]{2}-[0-9]{2}T[0-9]{2}:[0-9]{2}:[0-9]{2}"
            r"(?:\.[0-9]{1,6})?(?:Z|[+-][0-9]{2}:[0-5][0-9])$"
        )
    ),
]


class _ManifestBase(TypedDict):
    workflow_id: Name
    release_id: ReleaseId
    release_digest: ReleaseDigest
    release_version: ReleaseVersion
    operation_digests: dict[Name, ReleaseDigest]
    generator_version: str


class ReleaseManifestV1(_ManifestBase):
    schema_version: Literal[1]


class LogicManifestEntry(TypedDict):
    id: Name
    version: ReleaseVersion
    language: LanguageVersion
    evaluator: EvaluatorVersion
    profile: ProfileVersion


class ReleaseManifestV2(_ManifestBase):
    schema_version: Literal[2]
    logic_digests: dict[ReleaseDigest, LogicManifestEntry]


ReleaseManifest = ReleaseManifestV1 | ReleaseManifestV2


class ReleaseMaterial(Wire):
    spec: Workflow
    operations: Annotated[dict[Name, Operation], Field(max_length=20)]
    team: Annotated[str, Field(min_length=1, max_length=128)]

    @model_validator(mode="after")
    def pinned_workflow(self) -> "ReleaseMaterial":
        used = {node.operation for node in self.spec.nodes if node.operation}
        if used != set(self.operations) or any(
            key != operation.id for key, operation in self.operations.items()
        ):
            raise ValueError("Include exactly the operations pinned by the workflow.")
        if validate(self.spec, self.operations):
            raise ValueError("The published workflow is invalid for its pinned operations.")
        return self


class ReleaseRecord(Wire):
    id: ReleaseId
    workflow_id: Name
    version: ReleaseVersion
    digest: ReleaseDigest
    material: ReleaseMaterial
    created_at: WireTimestamp

    @field_validator("created_at")
    @classmethod
    def valid_timestamp(cls, value: str) -> str:
        datetime.fromisoformat(value)
        return value

    @model_validator(mode="before")
    @classmethod
    def verify_wire_material(cls, value: Any) -> Any:
        if isinstance(value, dict) and isinstance(value.get("material"), dict):
            if digest(value["material"]) != value.get("digest"):
                raise ValueError("The release digest does not match the wire material.")
        return value

    @model_validator(mode="after")
    def verified_release(self) -> "ReleaseRecord":
        if self.material.spec.id != self.workflow_id:
            raise ValueError("The release workflow ID does not match its pinned workflow.")
        if digest(self.material) != self.digest:
            raise ValueError("The release digest does not match the validated material.")
        return self


class ReleaseContract(Wire):
    schema_version: Literal[1, 2]
    release: ReleaseRecord

    @model_validator(mode="after")
    def bounded_contract(self) -> "ReleaseContract":
        if (self.schema_version == 2) != (self.release.material.spec.schema_version == 4):
            raise ValueError("Workflow and release contract versions do not match.")
        maximum = (
            LOGIC_ARTIFACT_MAX_BYTES if self.schema_version == 2 else RELEASE_CONTRACT_MAX_BYTES
        )
        if len(encoded(self).encode()) > maximum:
            raise ValueError("Release contract is too large.")
        if self.schema_version == 2:
            material = self.release.material
            WorkflowBundle.build(material.spec, list(material.operations.values()))
        return self

    @classmethod
    def load(cls, text: str | bytes) -> "ReleaseContract":
        try:
            document = loads_document(text, max_bytes=LOGIC_ARTIFACT_MAX_BYTES, max_depth=64)
            if (
                document.get("schema_version") != 2
                and len(text if isinstance(text, bytes) else text.encode())
                > RELEASE_CONTRACT_MAX_BYTES
            ):
                raise ValueError("Release contract is too large.")
            return cls.model_validate(document)
        except (ValueError, TypeError, RecursionError):
            raise ValueError(
                "Invalid release contract. Check its version, material and digest."
            ) from None

    def dumps(self) -> str:
        return encoded(self.model_validate(self))

    def manifest(self, generator_version: str) -> ReleaseManifest:
        release = self.model_validate(self).release
        common: _ManifestBase = {
            "workflow_id": release.workflow_id,
            "release_id": release.id,
            "release_digest": release.digest,
            "release_version": release.version,
            "operation_digests": {
                key: digest(release.material.operations[key])
                for key in sorted(release.material.operations)
            },
            "generator_version": generator_version,
        }
        if self.schema_version == 1:
            # Preserve the generated Python literal order for legacy releases.
            return {"schema_version": 1, **common}
        manifest: ReleaseManifestV2 = {
            "schema_version": 2,
            **common,
            "logic_digests": {
                key: {
                    "id": frozen.id,
                    "version": frozen.version,
                    "language": frozen.definition["language"],
                    "evaluator": frozen.definition["evaluator"],
                    "profile": frozen.definition["profile"],
                }
                for key, frozen in sorted(release.material.spec.logic_definitions.items())
            },
        }
        if len(encoded(manifest).encode()) > LOGIC_MANIFEST_MAX_BYTES:
            raise ValueError("Release manifest is too large.")
        return manifest

    def bundle(self) -> BundleContent:
        """Adapt pinned definitions to codegen without using the portable bundle size limit."""
        material = self.model_validate(self).release.material
        return BundleContent(
            workflow=material.spec,
            operations=[material.operations[key] for key in sorted(material.operations)],
        )
