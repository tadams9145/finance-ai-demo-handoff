"""Exact-subject fixture grants, checked at each protected boundary."""

import sqlite3

from eva_force.contracts.operations import CapabilityDenied
from eva_force.contracts.types import Principal


def require_grant(
    connection: sqlite3.Connection,
    principal: Principal,
    scope: str,
    subject: str | None,
    permission: str,
) -> None:
    app = connection.execute("SELECT enrolled FROM apps WHERE app=?", (principal.app,)).fetchone()
    if app is None or not app[0]:
        raise CapabilityDenied("access_denied")
    if subject is None:
        found = connection.execute(
            "SELECT 1 FROM grants WHERE app=? AND user=? AND scope=? AND permission=? LIMIT 1",
            (principal.app, principal.user, scope, permission),
        ).fetchone()
    else:
        found = connection.execute(
            "SELECT 1 FROM grants WHERE app=? AND user=? AND scope=? AND subject=? AND permission=?",
            (principal.app, principal.user, scope, subject, permission),
        ).fetchone()
    if found is None:
        raise CapabilityDenied("access_denied")
