"""Public EVA SDK: portable authoring plus an explicit transport boundary."""

from .async_client import AsyncClient
from .bound_workflow import BoundWorkflow, RunHandle, RunOutcome
from .bundles import ConnectorPack, Scenario, WorkflowBundle, compatibility
from .client import Client, StudioRequestError, StudioWaitTimeout
from .codegen import generate_client, generate_types
from .consumer_lock import check_consumer_lock, load_consumer_lock
from .contracts import (
    Binding,
    ChildPin,
    Edge,
    Extension,
    ExtensionLimits,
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
from .event_models import EventPage, RunEvent
from .finance import FinanceClient
from .instrumentation import (
    Instrumentation,
    InstrumentationEvent,
    create_opentelemetry_instrumentation,
)
from .logic_contract import (
    FrozenLogic,
    LogicDefinition,
    LogicPin,
    definition_digest,
    validate_definition_shape,
)
from .logic_records import (
    LogicAcknowledgement,
    LogicBatchReport,
    LogicDraft,
    LogicProposalReport,
    LogicTestReport,
    LogicUsage,
    ServiceIntent,
)
from .models import ChildRun
from .observation import EvidenceTrace
from .release_comparison import ReleaseChange, ReleaseComparison, compare_releases
from .release_contract import ReleaseContract, ReleaseManifest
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
from .testkit import (
    EventDeliveryFault,
    ReviewCase,
    ReviewSuite,
    SimulatedEventDisconnect,
    simulate_event_delivery,
)
from .transports import LoopbackTransport
from .validation import validate
from .workflow_diff import WorkflowChange, WorkflowDiff, compare_workflows, format_workflow_diff

__version__ = "0.10.0"
__all__ = [
    "FinanceClient",
    "FrozenLogic",
    "LogicAcknowledgement",
    "LogicBatchReport",
    "LogicProposalReport",
    "ServiceIntent",
    "LogicDefinition",
    "LogicDraft",
    "LogicPin",
    "LogicTestReport",
    "LogicUsage",
    "definition_digest",
    "validate_definition_shape",
    "AsyncClient",
    "BoundWorkflow",
    "ReleaseChange",
    "ReleaseComparison",
    "ReleaseContract",
    "ReleaseManifest",
    "RunHandle",
    "RunOutcome",
    "check_consumer_lock",
    "compare_releases",
    "generate_client",
    "load_consumer_lock",
    "CatalogResponse",
    "ConnectorResponse",
    "DraftResponse",
    "EventPage",
    "EventDeliveryFault",
    "SimulatedEventDisconnect",
    "simulate_event_delivery",
    "Instrumentation",
    "InstrumentationEvent",
    "create_opentelemetry_instrumentation",
    "RunEvent",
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
    "ChildPin",
    "ChildRun",
    "Extension",
    "ExtensionLimits",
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
