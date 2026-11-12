"""Public EVA SDK: portable authoring plus an explicit transport boundary."""

from .async_client import AsyncClient
from .bundles import ConnectorPack, Scenario, WorkflowBundle, compatibility
from .client import Client, StudioRequestError, StudioWaitTimeout
from .codegen import generate_types
from .contracts import (
    Binding,
    Edge,
    FieldSpec,
    FixtureCase,
    Node,
    Operation,
    Position,
    ReviewPolicy,
    ValueSchema,
    Workflow,
)
from .errors import RequestOutcome
from .observation import EvidenceTrace
from .response_models import (
    CatalogResponse,
    ConnectorResponse,
    DraftResponse,
    HistoryResponse,
    ImportPreviewResponse,
    OperationResponse,
    ReleaseResponse,
    ValidationResponse,
)
from .reviews import DecisionRequest, ReviewRecord
from .testkit import ReviewCase, ReviewSuite
from .transports import LoopbackTransport
from .validation import validate
from .workflow_diff import WorkflowChange, WorkflowDiff, compare_workflows, format_workflow_diff

__version__ = "0.5.0"
__all__ = [
    "AsyncClient",
    "CatalogResponse",
    "ConnectorResponse",
    "DraftResponse",
    "EvidenceTrace",
    "HistoryResponse",
    "ImportPreviewResponse",
    "LoopbackTransport",
    "OperationResponse",
    "ReleaseResponse",
    "RequestOutcome",
    "ReviewCase",
    "ReviewSuite",
    "ValidationResponse",
    "WorkflowChange",
    "WorkflowDiff",
    "compare_workflows",
    "format_workflow_diff",
    "generate_types",
    "DecisionRequest",
    "ReviewRecord",
    "ReviewPolicy",
    "Binding",
    "Client",
    "ConnectorPack",
    "Edge",
    "FieldSpec",
    "FixtureCase",
    "Node",
    "Operation",
    "Position",
    "Scenario",
    "StudioRequestError",
    "StudioWaitTimeout",
    "ValueSchema",
    "Workflow",
    "WorkflowBundle",
    "compatibility",
    "validate",
]
