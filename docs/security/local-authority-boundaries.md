# Local security boundary changes

This is a synthetic, disconnected branch. Fixture enrollment remains explicit opt-in and does not implement Entra authentication or APIM. New sessions have no grants. Fixture sign-in rotates the cookie and CSRF token.

Tool registration records its author and immutable operation digest. Approval requires approve_tool and an actor distinct from the registrant. Publication requires publish, records the publisher/time and release digest, and enforces publisher/author independence for any binding not on the closed local-fixture list (including nested child bindings). A published release is inactive until an actor with activate activates it. Quarantine blocks further admission/execution; restore returns to published, requiring activation again. Approval, publication, grant/revoke and release lifecycle changes commit their audit row atomically.

All run schema versions record a submitter. Admission/replay, claim, each effect and receipt commit recheck read+submit. Revocation is reported as access_revoked, with a bounded run_blocked event. No new receipt may be committed after that recheck fails. A previously dispatched external effect cannot be undone by this control; unknown effects still require reconciliation. No external effect was exercised here.

The new service commands are local trusted APIs, not an approved C24 deployment. The default fixture accounts are test principals, not enterprise identities. Live-binding qualification, private-logic sharing with an independent publisher, enterprise role assignments and Q9 refinement require owner review. Q14 still gates revocation surviving database restore.

Synthetic examples now require separate approver/activator clients. Old consumer automation that self-approves or assumes publish means activate must be changed explicitly before use. The requested Python full gate is distinct from packaged consumer browser/TypeScript qualification and any deployment validation; those must not be inferred from it.
