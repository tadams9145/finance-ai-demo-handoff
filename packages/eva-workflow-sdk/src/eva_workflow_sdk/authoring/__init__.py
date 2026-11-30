"""Public entry point for the offline, certified ACR Python authoring compiler."""

from ._canonical import AuthoringError, source_digest
from ._compiler import BuildRequest, BuildResult, compile_acr, validate_acr_declaration
from ._fixture_pins import LOCAL_ENVIRONMENT, LOCAL_PROFILE, LOCAL_PROFILE_DIGEST, LOCAL_WORKFLOW_ID
from ._registry import FixtureRegistry, load_local_registry

__all__ = [
    "LOCAL_ENVIRONMENT",
    "LOCAL_PROFILE",
    "LOCAL_PROFILE_DIGEST",
    "LOCAL_WORKFLOW_ID",
    "AuthoringError",
    "BuildRequest",
    "BuildResult",
    "FixtureRegistry",
    "compile_acr",
    "load_local_registry",
    "source_digest",
    "validate_acr_declaration",
]
