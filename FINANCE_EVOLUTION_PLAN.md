# Finance Desk evolution and rehearsal contract

2026-11-16. User authorized the complete orchestration plan: release evolution, durable consumer lifecycle, one foreground launcher, demonstrated UX improvements, packaged verification, stakeholder materials, independent review and local commits. Baseline is clean `10e7b27`, SDK/runtime 0.8.1 and Desk 0.1.0. Preserve previous artifacts, all databases, `../eva-force-backend-fixture`, ports 8820/8822 and user-owned services. No network dependencies, real connectors, deployment, persistent services or stakeholder messages.

## Ownership

| Owner | Exclusive files |
| --- | --- |
| Lead | This contract/progress/handoff, manifests, versions, `project/serve.py`, packaging/build scripts and integration |
| Sol release evolution | `examples/finance_review/evolution.py`, evolution bundle files, `project/prepare.py`, `tests/test_finance_release_evolution.py`, evolution walkthrough |
| Sol consumer lifecycle | `backend/finance_desk/`, `backend/tests/`, backend README |
| Sol launcher | `apps/finance-review-desk/project/launch.py`, `tests/test_finance_launcher.py`, launcher-specific documentation |
| Sol UX | `apps/finance-review-desk/frontend/src/`, frontend README; any necessary `studio-ui/src/`, Studio tests and UX-CONTRACT changes. Sole owner of existing shared UI primitives/styles/tokens |
| Sol verification | `scripts/finance_evolution_check.py`, `tests/test_finance_evolution_journey.py`, `docs/finance-rehearsal/`, new verification evidence |

No agent commits or edits another owner's files. Lead resolves interface changes before implementation. Old Finance contract remains a frozen baseline; this document defines additive evolution.

## First vertical slice

1. Publish v1 from the checked Finance workflow in a disposable copy of the seed.
2. Submit v1 assessments, including a pending independent review and an uncertain acknowledgement, retaining original application intents.
3. Register **new versioned operation IDs** for a changed synthetic guideline fixture; never overwrite or revoke operations pinned by v1. Modify the same workflow draft and publish v2 with the existing input/output shapes. V2 changes ACR-4101 from continue to return with a new synthetic guideline version and clear findings.
4. Verify v1 immutable contract bytes and v1 behavior survive draft editing and v2 publication. Publishing does not adopt a release in the consumer.
5. Generate a candidate client from the explicit published v2 contract. Require behavioral acknowledgement; refuse incompatible schemas even with acknowledgement.
6. Explicitly adopt v2 in the **same Desk database**, retaining v1 history and pending intents. Reopen/replay/decide/consume old records through their original release and key. New intents use v2. Restart and verify both releases still work.

## Release adoption interface

Existing `create_app` arguments remain compatible. Add keyword-only `adopt_release: bool = False` and `acknowledge_behavior_change: bool = False`. Default startup with a different configured release must still refuse. Explicit adoption compares the currently active immutable contract to the candidate with SDK `compare_releases`; breaking changes always refuse; behavior changes require acknowledgement. Same workflow and team required. Admission uses a transactional persisted active-release pointer, not a browser-selected release ID.

Persist immutable contracts by release ID/digest and stamp every assessment's release ID/digest **before dispatch**. Existing single-release databases migrate additively and atomically while opened with their original contract. Opening a legacy database directly with a different contract must refuse until its original contract is registered. No guessed binding or history rewriting. Once registered, historical records use verified persisted contracts and the SDK bound runtime to reopen/replay; the active generated binder is validated against its supplied contract. No arbitrary generated Python is stored or executed from SQLite.

Multiple processes must not silently disagree on the active release: an old-configured process detects the persisted active-pointer change and refuses new submissions until restarted; reads/replays of existing intents remain bound to their original release. A repeated request key resolves the original intent across adoption, never creates a v2 replacement. Candidate rejection and failed migration leave the prior state intact.

`GET /desk/releases` is read-authorized and team-scoped, returning `{active:{id,digest,version,workflow_id}, retained:[{id,digest,version,workflow_id,active}]}`. Assessment summaries/detail add `release_id`, `release_digest`, `release_version`. The UI distinguishes the active release for new requests from each historical record's release. Existing routes and authority remain unchanged. Do not expose another team's contract or release metadata.

Lead extends `serve.py` to accept `--adopt-release` and `--acknowledge-behavior-change`, forwarding the explicit flags only at startup. `prepare.py` remains a non-adopting generator; add an explicit baseline path option so repeated upgrades compare against the intended active release, not always the original seed. Reject output collisions and preserve original client directories. Generation/compatibility checks must be testable with an injected SDK transport; no loopback bypass.

## Foreground launcher

`launch.py --workspace PATH [--studio-port 8843] [--desk-port 8844] [--generated PATH] [--adopt-release] [--acknowledge-behavior-change]` starts the packaged Studio and Desk scripts as owned child processes, with the parent remaining in the foreground. It uses an already bootstrapped workspace; it must not reset, overwrite, silently create a new seed over, or otherwise repurpose an existing database. Verify distinct allowed loopback ports before spawning. Preserve occupied ports and user processes. Validate prerequisites and generated contract integrity before starting children. Bound readiness and surface startup failure without claiming ready; print URLs and process-scoped fixture codes only through the normal console, not persistent files. Handle interruption, either child exiting and partial startup by stopping and reaping only owned children, normally with SIGINT. No shell wrappers, detached sessions or OS persistence. Tests cover lifecycle with injected probes and real task-owned foreground helpers where feasible; live socket qualification remains separate.

## UX and stakeholder rehearsal

Improve demonstrated friction: clearly show which release new requests use, which release old work uses, and that publication does not adopt it; keep acknowledgement, review, reassessment and evidence distinctions intact. Preserve entered data, focus and responsive layouts. Use maintained design guidance and existing components/assets; no redesign for its own sake. Test changes with meaningful static/component logic checks. Browser/keyboard/axe/viewport claims require actual execution.

Prepare a self-contained stakeholder packet: facilitator script, fictional continue/return/reject/stale cases, before/after v1→v2 example, terminology/required-evidence questions, independent-review responsibility questions, feedback sheet and acceptance rubric. Leave participant decisions, timings and observations blank/unmeasured. Do not send the packet or invent Finance approval. The operational trace and receipt/evidence distinction remains explicit.

## Verification and delivery

Rehearse exact packaged code in a disposable external environment with SDK 0.8.1, generated modules, new consumer wheel and actual built UI assets. Cover legacy migration, release preservation, explicit/non-acknowledged/breaking adoption, stale active processes, concurrent intent keys, unknown admission/decision recovery across adoption and restart, pending v1 approval after v2 adoption, duplicate handoffs, per-release events/cursors and authorization. Run appropriate typing/style/build/regression tests. Preserve failed checks and resolve defects without weakening assertions. Lead owns versioning: Desk 0.2.0; SDK stays 0.8.1 unless a confirmed SDK change requires a new patch.

Build only into new isolated directories. Record source/build/package hashes, review the actual code and artifacts with independent GPT-6 Astra high effort, fix confirmed findings, obtain focused re-review and commit milestones locally. No push or external publication.

The user previously deferred blocked live HTTP/browser qualification. Do not keep reattempting it or bypass restrictions. Prepare the launcher and offline verification independently. Stakeholder feedback, live UI checks and first-time usability remain open if unavailable; do not call those criteria complete.
