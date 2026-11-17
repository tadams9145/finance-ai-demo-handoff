"""Read-only checks for an explicitly selected synthetic Studio origin."""

import time
from typing import Annotated, Any, Literal

from pydantic import Field, model_validator

from .client import Client, _identifier, _read_model
from .contracts import Wire
from .errors import StudioRequestError
from .transports import LoopbackTransport

VersionList = Annotated[list[Annotated[int, Field(ge=1, le=65535)]], Field(max_length=16)]


class _Capabilities(Wire):
    schema_version: Literal[1]
    runtime_version: Annotated[
        str, Field(pattern=r"^(0|[1-9][0-9]{0,9})(\.(0|[1-9][0-9]{0,9})){2}$")
    ]
    mode: Literal["offline"]
    workflow_schema_versions: VersionList
    release_contract_versions: VersionList
    event_envelope_versions: VersionList
    logic_languages: list[str] | None = None
    logic_evaluators: list[str] | None = None
    logic_profiles: list[str] | None = None
    logic_source_formats: list[str] | None = None
    logic_proposal_providers: list[str] | None = None
    logic_extension_kinds: list[str] | None = None
    logic_child_calls: bool | None = None

    @model_validator(mode="after")
    def unique_versions(self) -> "_Capabilities":
        for versions in (
            self.workflow_schema_versions,
            self.release_contract_versions,
            self.event_envelope_versions,
        ):
            if len(versions) != len(set(versions)):
                raise ValueError("Expected unique capability versions.")
        logic_ready = 4 in self.workflow_schema_versions
        for values in (self.logic_languages, self.logic_evaluators, self.logic_profiles):
            if logic_ready and (not values or len(values) > 16 or len(values) != len(set(values))):
                raise ValueError("Expected unique custom logic capability versions.")
        for optional in (
            self.logic_source_formats,
            self.logic_proposal_providers,
            self.logic_extension_kinds,
        ):
            if optional is not None and (len(optional) > 16 or len(optional) != len(set(optional))):
                raise ValueError("Expected unique optional logic capabilities.")
        return self


def live_readiness(
    origin: str,
    *,
    sdk_version: str,
    timeout: float,
    release_id: str | None,
    release_digest: str | None,
    access_code: str | None,
) -> dict[str, Any]:
    """Check authenticated read capabilities and an optional exact release pin."""
    if type(timeout) not in (float, int) or not 0.01 <= timeout <= 30:
        raise ValueError("Use a doctor timeout between 0.01 and 30 seconds.")
    if release_id is not None:
        _identifier(release_id, r"rel_[a-f0-9]{24}")
    if release_digest is not None:
        _identifier(release_digest, r"[a-f0-9]{64}")
    report: dict[str, Any] = {
        "ready": False,
        "session": "unverified",
        "capabilities": "unverified",
        "release": "not_requested" if release_id is None else "unverified",
    }
    deadline = time.monotonic() + timeout
    try:
        with (
            LoopbackTransport(origin, timeout=timeout, _budget_end=deadline) as transport,
            Client(transport) as client,
        ):
            report["session"] = "opened"
            if access_code is not None:
                client.sign_in_fixture(access_code)
            capabilities = _read_model(_Capabilities, client._call("GET", "/api/capabilities"))
            report["session"] = "read_authorized"
            report["runtime_version"] = capabilities.runtime_version
            report["release_contract_versions"] = capabilities.release_contract_versions
            report["event_envelope_versions"] = capabilities.event_envelope_versions
            compatible = (
                capabilities.runtime_version == sdk_version
                and {1, 2, 3}.issubset(capabilities.workflow_schema_versions)
                and 1 in capabilities.release_contract_versions
                and 1 in capabilities.event_envelope_versions
            )
            logic_ready = (
                4 in capabilities.workflow_schema_versions
                and 2 in capabilities.release_contract_versions
                and "eva.logic/1" in (capabilities.logic_languages or ())
                and "eva.eval/1" in (capabilities.logic_evaluators or ())
                and "bounded/1" in (capabilities.logic_profiles or ())
            )
            report["custom_logic"] = {
                "ready": logic_ready,
                "languages": capabilities.logic_languages or [],
                "evaluators": capabilities.logic_evaluators or [],
                "profiles": capabilities.logic_profiles or [],
                "source_formats": capabilities.logic_source_formats or [],
                "proposal_providers": capabilities.logic_proposal_providers or [],
                "extension_kinds": capabilities.logic_extension_kinds,
                "child_calls": capabilities.logic_child_calls,
            }
            report["capabilities"] = "compatible" if compatible else "incompatible"
            if release_id is not None and 1 in capabilities.release_contract_versions:
                contract = client.get_release_contract(release_id)
                report["release_id"] = contract.release.id
                report["release_digest"] = contract.release.digest
                unavailable = sorted(
                    {
                        frozen.definition["evaluator"]
                        for spec in contract.release.material.spec.transitive_workflows()
                        for frozen in spec.logic_definitions.values()
                        if frozen.definition["evaluator"]
                        not in (capabilities.logic_evaluators or ())
                    }
                )
                if unavailable:
                    report["unavailable_release_evaluators"] = unavailable
                spec = contract.release.material.spec
                extension_kinds = {
                    extension.kind
                    for item in spec.transitive_workflows()
                    for extension in item.extensions.values()
                }
                if extension_kinds:
                    if capabilities.logic_extension_kinds is None:
                        report["release_extensions"] = "unverified"
                    else:
                        unavailable_extensions = sorted(
                            extension_kinds - set(capabilities.logic_extension_kinds)
                        )
                        if unavailable_extensions:
                            report["unavailable_release_extensions"] = unavailable_extensions
                if spec.child_releases and capabilities.logic_child_calls is not True:
                    report["release_child_calls"] = (
                        "unverified" if capabilities.logic_child_calls is None else "unavailable"
                    )
                report["release"] = (
                    "verified"
                    if release_digest in (None, contract.release.digest)
                    else "digest_mismatch"
                )
            if time.monotonic() >= deadline:
                report["code"] = "deadline_exceeded"
            elif not compatible:
                report["code"] = "incompatible_runtime"
            elif report["release"] == "digest_mismatch":
                report["code"] = "release_digest_mismatch"
            elif report.get("unavailable_release_evaluators"):
                report["code"] = "unsupported_evaluator"
            elif report.get("unavailable_release_extensions"):
                report["code"] = "extension_unavailable"
            elif report.get("release_child_calls") == "unavailable":
                report["code"] = "child_calls_unavailable"
            elif report.get("release_extensions") or report.get("release_child_calls"):
                report["code"] = "dependency_capabilities_unverified"
            else:
                report["ready"] = True
    except StudioRequestError as error:
        report["code"] = "deadline_exceeded" if time.monotonic() >= deadline else error.code
    return report
