"""Hosted sign-in boundary. Trusts platform principal headers only in `entra` mode.

The platform's built-in sign-in adds X-MS-CLIENT-PRINCIPAL and its companions after it
has authenticated the person. The Studio re-reads them on every request, keys the person
by object ID, and derives permissions from app roles. Nothing here calls a tenant.
"""

import base64
import binascii
import json
import re
from collections.abc import Mapping
from dataclasses import dataclass
from typing import TYPE_CHECKING, Any, Literal

from . import finance
from .contracts import Denied
from .demo_identities import PERMISSIONS, in_pricing_review

if TYPE_CHECKING:
    from starlette.datastructures import Headers

    from .runtime import Studio

TEAM = "lab"
OBJECT_ID_CLAIMS = frozenset(
    {"http://schemas.microsoft.com/identity/claims/objectidentifier", "oid"}
)
# App role value -> demo identity whose permissions the role carries.
APP_ROLES = {
    "Developer": "developer",
    "RuleOwner": "rule-owner",
    "Analyst": "analyst",
    "ReleaseOwner": "release-owner",
    "Requester": "requester",
    "Reviewer": "reviewer",
}
ROLE_LABELS = {
    "developer": "Developer",
    "rule-owner": "Rule owner",
    "analyst": "Analyst",
    "release-owner": "Release owner",
    "requester": "Requester",
    "reviewer": "Reviewer",
}
# Rights that may never be held together: whoever builds a release may not approve
# its tools or activate it. Authoring an uncertified workflow is building one too.
# Suspending or restoring a version only stops it, so it is not a releasing right.
_AUTHORING = frozenset({"author", "author_rule", "author_uncertified", "publish"})
_RELEASING = frozenset({"approve_tool", "activate"})
# Hosted responses keep each code but describe it without local-fixture wording.
HOSTED_MESSAGES = {
    "permission_denied": "Your current role does not permit this.",
    "finance_role_denied": "Your current role cannot act in this division.",
    "independent_reviewer": "A different person must review this request.",
    "session_expired": "The studio session expired. Reload to start a new session.",
    "queue_full": "This workspace has 100 unfinished runs.",
    "finance_case_limit": "The workspace case limit was reached.",
    "checkpoint_limit": "The checkpoint limit was exceeded.",
}
_OBJECT_ID = re.compile(r"[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}")
_MAX_PRINCIPAL = 16 * 1024


@dataclass(frozen=True)
class Boundary:
    """Hosted request boundary shared by both sign-in modes."""

    sign_in_mode: Literal["local", "entra"]
    public_origin: str
    allowed_hosts: tuple[str, ...]
    secure_cookies: bool
    idle_seconds: int = 1800


@dataclass(frozen=True)
class Principal:
    subject: str
    roles: tuple[str, ...]


def sign_in_required() -> Denied:
    return Denied("sign_in_required", "Sign in through the platform to use this studio.", 401)


def _single(headers: "Headers", name: str) -> str:
    values = headers.getlist(name)
    if len(values) != 1 or not values[0].isascii():
        raise sign_in_required()
    return values[0]


def _unique_object(pairs: list[tuple[str, Any]]) -> dict[str, Any]:
    keys = [key for key, _ in pairs]
    if len(keys) != len(set(keys)):
        raise ValueError("duplicate key")
    return dict(pairs)


def read_principal(headers: "Headers") -> Principal:
    """Parse the platform principal strictly. Any doubt is a refusal."""
    encoded = _single(headers, "x-ms-client-principal")
    header_id = _single(headers, "x-ms-client-principal-id").lower()
    if _single(headers, "x-ms-client-principal-idp").lower() != "aad":
        raise sign_in_required()
    if len(encoded) > _MAX_PRINCIPAL:
        raise sign_in_required()
    try:
        document = json.loads(
            base64.b64decode(encoded, validate=True), object_pairs_hook=_unique_object
        )
    except (binascii.Error, ValueError, UnicodeDecodeError, RecursionError):
        raise sign_in_required() from None
    if not isinstance(document, dict) or document.get("auth_typ") != "aad":
        raise sign_in_required()
    claims, role_type = document.get("claims"), document.get("role_typ")
    if not isinstance(claims, list) or not isinstance(role_type, str):
        raise sign_in_required()
    object_ids, roles = set(), set()
    for claim in claims:
        if not (
            isinstance(claim, dict)
            and isinstance(claim.get("typ"), str)
            and isinstance(claim.get("val"), str)
        ):
            raise sign_in_required()
        if claim["typ"] in OBJECT_ID_CLAIMS:
            object_ids.add(claim["val"].lower())
        elif claim["typ"] in (role_type, "roles") and claim["val"] in APP_ROLES:
            roles.add(APP_ROLES[claim["val"]])
    if len(object_ids) != 1:
        raise sign_in_required()
    (subject,) = object_ids
    if not _OBJECT_ID.fullmatch(subject) or subject != header_id:
        raise sign_in_required()
    return Principal(subject, tuple(sorted(roles)))


def permissions(roles: tuple[str, ...]) -> list[str]:
    granted = {right for role in roles for right in PERMISSIONS[role]}
    if granted & _AUTHORING and granted & _RELEASING:
        return []
    return sorted(granted)


def labels(roles: tuple[str, ...] | list[str]) -> list[str]:
    return [ROLE_LABELS[role] for role in sorted(roles) if role in ROLE_LABELS]


def sync(service: "Studio", person: Principal) -> list[str]:
    """Write the rights the current roles imply. Runs on every request; writes only changes."""
    rights = permissions(person.roles)
    record = {"enabled": bool(rights), "permissions": rights}
    grant = {
        "divisions": [finance.DIVISION],
        "approval_levels": [finance.APPROVAL_LEVEL] if "review" in rights else [],
    }
    with finance.transaction(service):
        current: Mapping[str, Any] | None = service.get(
            "principal", person.subject, TEAM, required=False
        )
        if current != record:
            finance.write(service, TEAM, "principal", person.subject, record)
        held = service.get("finance_grant", person.subject, TEAM, required=False)
        if in_pricing_review(rights) and held != grant:
            finance.write(service, TEAM, "finance_grant", person.subject, grant)
    return rights
