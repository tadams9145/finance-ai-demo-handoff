# Post-demo ACR qualification

16 November 2026. Starting point: `3cb8dcc` on
`codex/visual-workflow-experiment`, with a clean working tree.

The user authorized finishing remaining work and explicitly selected **keep
synthetic policy**. The existing offline contract remains in force: no invented
Finance rules, live model/provider calls, Springboard write-back, SAP posting,
enterprise deployment or external publication. DSR remains separate.

## Delivered follow-up

Desk 0.3.1 completes the actionable offline follow-up. A0–A4 retain their bounded
synthetic scope; A5 remains partially qualified because browser and human gates
are still open. SDK/runtime 0.9.0 and the fictional policy are unchanged.

| Fix | Verification |
| --- | --- |
| Freeze dossier controls during pending save; retain values on failure | Disabled fieldset/control and retained-value render checks |
| Bind reads to the current route; ignore obsolete responses and preserve navigation during mutation acknowledgement | Deferred, aborted and out-of-order controller tests |
| Clear receipts/diagnostics on explicit access denial; label retained evidence after transient failure | 401/403/404, 503 and assessment-switch tests |
| Gate review and original-decision replay on fresh role/division/approval-level policy | Allowed/revoked grant, business return and replay tests; server authorization unchanged |
| Restore a close-editor focus destination and name focusable timelines | Declared semantics checked; actual focus/scroll remains a browser gate |
| Pin simulator draft generation/revision/sequence until explicit current-context selection | Snapshot advance, same-revision supersession and blank/typed field tests |
| Repair static JSX audit termination without modifying the installed tool | Five regressions, pinned upstream hash, strict findings preserved, exclusive output creation |

Sol agents performed the audit repair, read-only triage and UI implementation with
separate ownership. The lead integrated, packaged and verified the changes. Astra
high reviewed actual source, generated clients, artifacts and evidence. It found
no confirmed product regression; it identified a stale SDK source-reuse claim,
corrected in `sdk-reuse-final.json`. Focused final artifact review is recorded below.

## Qualification boundaries

The available tool registry has no Browser app control connection or CUA fallback.
Actual Chrome, axe, keyboard/focus and desktop/laptop/narrow visual qualification
cannot be replaced by static scans or server-rendered components. These remain
open until that connection is available. The demo itself is not a measured human
usability or Finance acceptance exercise.

The maintained C01–C12 register remains authoritative. Approved pricing, routing,
SLA, risk, escalation, retention and additional change-family answers have not
been supplied. The selected synthetic policy is deliberately unchanged. Genuine
model-backed operations also require a separately specified capability and model
configuration; the existing workflow remains deterministic and is not presented
as a tested LLM agent.

Existing accepted builds, seed/demo databases, open drafts and historical evidence
are preserved. The unrelated Python service on 127.0.0.1:8085 was untouched.
HTTP rehearsals used disposable external copies and task-owned foreground
launchers on verified unused loopback ports 8853/8854. They stopped normally.

## Final evidence

All paths below are under `provenance/finance-acr-qualification/`.

| Check | Actual result | Evidence |
| --- | --- | --- |
| Full Python regression | 992 passed; 22 dependency deprecation warnings | `python-final.txt` |
| Frontend typechecks, tests and isolated production builds | Passed; 25 Desk tests, four Studio authoring tests, eight Inspector render cases | `frontend-r2/checks.json` and adjacent logs |
| Ruff, strict Python typing, Prettier and source/doc whitespace | Passed; five audit regressions rerun after typing correction | `static-final.txt` |
| Installed consumer projects | F01–F11, Python/TypeScript parity, exact generated examples, retention/recovery and legacy coexistence passed | `consumer-installed-r4.json` |
| Actual packaged loopback HTTP | Approve/return/reject, supersession, assignment, cursor and lost-acknowledgement restart/recovery passed | `consumer-live-r4.json` |
| Project integrity | 67 project files, 86 source fingerprints and archive match; no Desk build/source drift | `artifact-verification-r4.json` |
| Reused SDK | All artifacts and executable sources unchanged; one documented UX contract change | `sdk-reuse-final.json` |
| Scoped static UI audit | Completed; strict exit 1 retains five raw false positives, not a clean strict pass | `audit-strict-final-r2.json`, `audit-inputs-final-r2.json`, `audit-method.md` |
| Chrome/axe/viewport/keyboard interaction | Blocked: no callable permitted browser connection; no screenshots | This report |
| First-time usability and Finance-owner acceptance | Unmeasured | This report |

The static findings concern global textarea styles and the shared Button's forwarded
event props. Their source adjudication does not replace browser accessibility checks.
Earlier baseline, failed formatting/typing checks, pre-final audits, frontend r1
and package r3 reports are retained. The final frontend r2/package r4 were rebuilt
after a test-only formatting correction. Earlier `sdk-reuse.json` predates the
UX contract update and is not the final SDK source-drift report.
The full staged whitespace check flags whitespace in generated Vite vendor bundles
(`staged-whitespace.txt`). Those artifact bytes are preserved to match their hashes;
the separately scoped source/documentation whitespace check passes.

## Reproduce and open

The frontend check uses installed dependencies and a disposable Desk copy. It
requires a new output directory and records commands, logs and source hashes:

```sh
.venv/bin/python scripts/verify_finance_frontend.py --output provenance/finance-acr-qualification/frontend-next
```

Static audit: `.venv/bin/python scripts/frontend_audit.py . --mode strict`.
This prints the report without overwriting earlier evidence. See `audit-method.md`
for the pinned local auditor requirement and optional explicit path.

Accepted project: `build/finance-acr-business-20261116-r4/project`.
Archive: `build/finance-acr-business-20261116-r4/eva-finance-desk-0.3.1-project.tar.gz`.
Published seed release: `rel_c11e92080a394de281235edd`, with unchanged workflow
digest `42ee3f2af2d104284510806059e4cd4a747595c9d9da73c607f138c033ce1037`.
Project manifest SHA-256:
`a3fa9e75a07ac38aeae4b990ac5f242543bebc0e9f473cd8645c5e3e7b18606f`.

To open a fresh preview from the repository root, first verify 8853/8854 are free.
Copy the package before bootstrapping, keeping the accepted artifact unchanged:

```sh
eva_preview_root=$(mktemp -d /tmp/eva-finance-preview-031.XXXXXX)
cp -R build/finance-acr-business-20261116-r4/project "$eva_preview_root/project"
cd "$eva_preview_root/project"
python3.12 bootstrap.py --environment .venv --workspace workspace
.venv/bin/python launch.py --workspace workspace --workspace-mode business --studio-port 8853 --desk-port 8854
```

Studio: http://127.0.0.1:8853/. Desk: http://127.0.0.1:8854/. Use the foreground
console's temporary fixture codes. Ctrl-C stops both children. This fresh workspace
does not replace the retained demo. No owned preview is intentionally left running.

## Focused independent review

Astra high completed focused re-review with **no unresolved confirmed findings**.
It independently verified all 67 project hashes, 86 source fingerprints, 68 archive
members, exact regeneration of both clients, all 57 frontend source fingerprints,
packaged Desk assets and the artifact identities in installed/HTTP evidence. It
confirmed the corrected SDK reuse report: five artifact hashes unchanged, one
disclosed non-executable UX documentation delta. Its validation review used the
recorded test results; it did not claim to rerun the entire suite or a browser.

The initial evidence issue was resolved and re-reviewed. The browser, accessibility,
human usability and Finance-owner gates above remain open; this delivery does not
qualify the complete original ACR process or a production deployment.
