"""Role permissions for the synthetic pricing review."""

from typing import TYPE_CHECKING

from . import finance

if TYPE_CHECKING:
    from .runtime import Studio


PERMISSIONS = {
    "developer": ("read", "submit", "author", "author_uncertified", "publish"),
    "analyst": ("read", "author", "publish"),
    "release-owner": ("read", "approve_tool", "activate", "manage_releases"),
    "requester": ("read", "submit"),
    "reviewer": ("read", "review"),
}


def seed_local_roles(service: "Studio", team: str) -> None:
    for subject, permissions in PERMISSIONS.items():
        if service.get("principal", subject, team, required=False) is None:
            service.put(
                "principal", subject, team, {"enabled": True, "permissions": list(permissions)}
            )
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
