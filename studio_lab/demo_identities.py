"""Role permissions for the synthetic pricing review."""

from typing import TYPE_CHECKING

from . import finance

if TYPE_CHECKING:
    from .runtime import Studio


PERMISSIONS = {
    "developer": ("read", "submit"),
    "analyst": ("read", "author", "publish"),
    "release-owner": ("read", "approve_tool", "activate"),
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
