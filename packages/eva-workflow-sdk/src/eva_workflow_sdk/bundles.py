"""Portable data-only workflow packages. Digests detect changes, not publisher trust."""

from typing import Annotated, Any, Literal

from pydantic import (
    Field,
    SerializerFunctionWrapHandler,
    field_serializer,
    model_serializer,
    model_validator,
)

from .certified_types import CertifiedType, carried
from .contracts import (
    Name,
    Operation,
    Wire,
    Workflow,
    check_payload,
    digest,
    encoded,
    loads_document,
)
from .logic_contract import LOGIC_ARTIFACT_MAX_BYTES
from .validation import validate


class ConnectorPack(Wire):
    id: Name
    version: Annotated[str, Field(pattern=r"^[0-9]+\.[0-9]+\.[0-9]+$")]
    operations: Annotated[list[Operation], Field(min_length=1, max_length=20)]

    @model_validator(mode="after")
    def unique_operations(self) -> "ConnectorPack":
        if len({op.id for op in self.operations}) != len(self.operations):
            raise ValueError("Connector operations must have unique versioned IDs.")
        if any(op.connection != "synthetic-fixture" for op in self.operations):
            raise ValueError("Connector extensions in this milestone are synthetic fixtures.")
        return self


class Scenario(Wire):
    name: Name
    inputs: dict[str, Any]
    status: Literal["completed", "blocked", "awaiting_review"]
    expected_fields: dict[str, Any] = Field(default_factory=dict)
    reason: (
        Literal["fixture_unavailable", "stale_source", "case_unavailable", "customer_unavailable"]
        | None
    ) = None

    @model_validator(mode="after")
    def outcome(self) -> "Scenario":
        if self.status == "blocked" and (not self.reason or self.expected_fields):
            raise ValueError("Blocked scenarios require a reason and no expected result.")
        if self.status == "completed" and (self.reason or not self.expected_fields):
            raise ValueError("Completed scenarios require expected result fields.")
        if self.status == "awaiting_review" and (self.reason or self.expected_fields):
            raise ValueError("Waiting scenarios do not contain a result or failure.")
        if len(encoded(self.expected_fields).encode()) > 16000:
            raise ValueError("Expected result is too large.")
        return self


class BundleContent(Wire):
    workflow: Workflow
    operations: Annotated[list[Operation], Field(max_length=20)]
    tests: Annotated[list[Scenario], Field(max_length=12)] = Field(default_factory=list)
    # The full definition of the certified type the workflow is pinned to, and only then.
    certified_type: CertifiedType | None = None

    @field_serializer("certified_type")
    def exact_definition(self, kind: CertifiedType | None) -> dict[str, Any] | None:
        return None if kind is None else kind.document()

    @model_serializer(mode="wrap")
    def portable(self, handler: SerializerFunctionWrapHandler) -> dict[str, Any]:
        result: dict[str, Any] = handler(self)
        if self.certified_type is None:
            result.pop("certified_type", None)  # A bundle with no type keeps its digest.
        return result

    @model_validator(mode="after")
    def closed_package(self) -> "BundleContent":
        catalog = {op.id: op for op in self.operations}
        used = {node.operation for node in self.workflow.nodes if node.operation}
        if len(catalog) != len(self.operations) or used != set(catalog):
            raise ValueError("Include exactly the unique operations used by this workflow.")
        if validate(self.workflow, catalog, types=carried(self.workflow, self.certified_type)):
            raise ValueError("The bundled workflow is not valid.")
        if len({test.name for test in self.tests}) != len(self.tests):
            raise ValueError("Scenario names must be unique.")
        for test in self.tests:
            check_payload(self.workflow.inputs, test.inputs)
        return self


class WorkflowBundle(Wire):
    format: Literal["eva.workflow.bundle"] = "eva.workflow.bundle"
    version: Literal[1, 2] = 1
    content: BundleContent
    digest: Annotated[str, Field(pattern=r"^[a-f0-9]{64}$")]

    @model_validator(mode="before")
    @classmethod
    def verify_wire_content(cls, value: Any) -> Any:
        if (
            type(value) is dict
            and value.get("version") == 2
            and type(value.get("content")) is dict
            and digest(value["content"]) != value.get("digest")
        ):
            raise ValueError("The bundle digest does not match its exact wire content.")
        return value

    @model_validator(mode="after")
    def verified(self) -> "WorkflowBundle":
        if (self.version == 2) != (self.content.workflow.schema_version == 4):
            raise ValueError("Workflow and bundle versions do not match.")
        if digest(self.content) != self.digest:
            raise ValueError("The bundle digest does not match its content.")
        if len(encoded(self).encode()) > (LOGIC_ARTIFACT_MAX_BYTES if self.version == 2 else 65536):
            raise ValueError("Bundle is too large.")
        return self

    @classmethod
    def build(
        cls,
        workflow: Workflow,
        operations: list[Operation],
        tests: list[Scenario] | None = None,
        *,
        certified_type: CertifiedType | None = None,
    ) -> "WorkflowBundle":
        content = BundleContent(
            workflow=workflow,
            operations=operations,
            tests=tests or [],
            certified_type=certified_type,
        )
        return cls(
            version=2 if workflow.schema_version == 4 else 1,
            content=content,
            digest=digest(content),
        )

    @classmethod
    def load(cls, text: str | bytes) -> "WorkflowBundle":
        try:
            document = loads_document(text, max_bytes=LOGIC_ARTIFACT_MAX_BYTES, max_depth=64)
            if (
                document.get("version") != 2
                and len(text if isinstance(text, bytes) else text.encode()) > 65536
            ):
                raise ValueError("Bundle is too large.")
            return cls.model_validate(document)
        except (ValueError, TypeError, RecursionError):
            raise ValueError(
                "Invalid workflow bundle. Check the contracts, tests and digest."
            ) from None

    def dumps(self) -> str:
        # Compact canonical JSON keeps the 64 KB bound identical to the wire representation.
        return encoded(self) + ("\n" if self.version == 1 else "")


def compatibility(before: Operation, after: Operation) -> dict[str, Any]:
    """Conservative contract comparison; execution and fixture changes always need review."""
    from .contracts import ValueSchema, assignable

    old_in = ValueSchema(type="object", properties=before.inputs)
    new_in = ValueSchema(type="object", properties=after.inputs)
    old_out = ValueSchema(type="object", properties=before.outputs)
    new_out = ValueSchema(type="object", properties=after.outputs)
    reasons = []
    if not assignable(old_in, new_in):
        reasons.append("input_contract")
    if not assignable(new_out, old_out):
        reasons.append("output_contract")
    if before.connection != after.connection:
        reasons.append("connection_kind")
    changed = digest(before) != digest(after)
    return {
        "compatible": not reasons,
        "reasons": reasons,
        "changed": changed,
        "new_operation_id_required": changed and before.id == after.id,
        "review_required": changed,
    }
