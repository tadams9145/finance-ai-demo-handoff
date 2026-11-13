# Finance Review Desk backend

The FastAPI application exposes the synthetic ACR queue, local assessment history, and verified Studio evidence. The optional developer runtime hosts Studio separately. This app uses the public Python SDK and the generated binder for an immutable Finance release.

Pass `client_factory`, `bind_workflow`, `release_contract`, `queue_records`, and `db_path` as keyword arguments to `finance_desk.app.create_app`. The factory must construct a fresh SDK client with its own upstream cookie for each explicit sign-in. Use `Client.loopback(studio_origin)` for the standalone local project. The optional `origin` argument pins the desk's own origin. The project host also restricts its listening address and accepted Host values.

The browser opens `GET /desk/session` for a desk cookie and CSRF value, then submits a fixture code printed by the Studio host. The desk rotates its cookie and CSRF after successful sign-in. It uses a fresh Studio authorization check for every API action. Submit and replay require the Studio `submit` permission. Decisions require `review` and Studio independently checks the reviewer, packet, and evidence. Local event pulls and saving approved handoffs require a current team `read` grant. The desk stores its clients in memory and closes them on replacement or shutdown.

The assessment list returns the latest 200 local summaries. Authorized reviewers also see matching current Studio review metadata, including runs the submitter has yet to reopen. The detail route reads the current run and review. Pending local decision intents are visible to their original reviewer.

Use a local SQLite file for each pinned release and Studio workspace. Starting the desk again preserves its assessment, decision, event and handoff records. Sign in again to access them. The desk persists inputs and request keys before dispatch. Reopen an assessment to observe an acknowledged run. If admission remains unknown, only the original submitter can explicitly replay the same intent. An unresolved decision uses the same packet digest, decision, reason and key. When Studio has already recorded that exact decision, a read can recover the acknowledgement without dispatching a new write.

Event pulls read one bounded page at a time and transactionally persist deduplicated event IDs with the cursor. If retention expires the cursor, explicitly reconcile against the current run snapshot before pulling again. The desk keeps evidence receipts separate from execution diagnostics and event metadata.

A handoff contains the exact verified approved publication, publication receipt ID, release identity, packet digest and decision. Repeated consume requests return the single local COE record for that run. Its Springboard status is `not_connected`. All data and decisions are synthetic. An approved `return` recommends changes to an ACR. Springboard approval and SAP posting remain outside this desk.

Backend tests use in-process ASGI and local temporary databases. They exercise the app boundary and persistence without opening ports. The project verification runner additionally uses the actual generated binder and isolated Studio runtime.
