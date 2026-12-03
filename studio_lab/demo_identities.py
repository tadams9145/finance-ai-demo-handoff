"""Role permissions for the synthetic pricing review."""

from typing import TYPE_CHECKING

from . import finance

if TYPE_CHECKING:
    from collections.abc import Iterable, Sequence

    from .runtime import Studio


PERMISSIONS = {
    "developer": ("read", "submit", "author", "author_uncertified", "publish"),
    "analyst": ("read", "author", "publish"),
    "release-owner": ("read", "approve_tool", "activate", "manage_releases"),
    "requester": ("read", "submit"),
    "reviewer": ("read", "review"),
}
# Sets an earlier version seeded. A principal holding exactly one of them is upgraded to the
# current set; any other set was changed deliberately and is left alone.
SUPERSEDED: dict[str, tuple[frozenset[str], ...]] = {
    "developer": (frozenset({"read", "submit"}),),
    "release-owner": (frozenset({"read", "approve_tool", "activate"}),),
}


def seed_principal(
    service: "Studio",
    team: str,
    subject: str,
    permissions: "Sequence[str]",
    superseded: "Iterable[frozenset[str]]" = (),
) -> None:
    """Create a missing principal, or bring one still holding a superseded set up to date."""
    record = service.get("principal", subject, team, required=False)
    if record is None:
        service.put("principal", subject, team, {"enabled": True, "permissions": list(permissions)})
    elif set(record["permissions"]) in superseded:
        service.put("principal", subject, team, {**record, "permissions": list(permissions)})


def seed_local_roles(service: "Studio", team: str) -> None:
    for subject, permissions in PERMISSIONS.items():
        seed_principal(service, team, subject, permissions, SUPERSEDED.get(subject, ()))
    finance.provision(
        service,
        team,
        reviewers={subject: "review" in rights for subject, rights in PERMISSIONS.items()},
    )


def seed_demo(service: "Studio", team: str) -> None:
    from . import pricing_demo
    from .contracts import Denied, digest

    seed_local_roles(service, team)
    for part in pricing_demo.operations():
        record = service.get("operation", part.id, team, required=False)
        if record is None:
            service.register(team, part, actor="analyst")
        elif digest(record["operation"]) != digest(part):
            raise Denied("operation_exists", "The workspace contains a different operation.", 409)
        ownership = service.get("operation_governance", part.id, team)
        if (
            record is None
            or record["status"] != "approved"
            or ownership.get("approved_by") != "release-owner"
        ):
            service.approve(team, part.id, actor="release-owner")
