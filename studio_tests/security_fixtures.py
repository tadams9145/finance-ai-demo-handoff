"""Explicit trusted test enrollment; never installed in the application package.

Legacy functional tests used the now-removed anonymous-to-author bootstrap.
These helpers declare their authenticated test identity instead. Authentication
boundary regressions always use the real unauthenticated TestClient.
"""


def enroll_test_principal(transport, subject="author", team="lab"):
    token, _ = transport.app.state.sessions.mint(team, subject)
    transport.cookies.set("studio_session", token)
