# Independent M0–M3 engineering review

Reviewed 12 November 2026 against baseline `5a37ea0`, M0 `506b92b`,
M1 `34820b5`/`376b1a6`, M2 `94955d7`, and the uncommitted M3 implementation.
The review was read-only apart from this report and disposable files under the
system temporary directory. No listeners, browsers, downloads, existing databases,
production services, commits, or implementation files were changed by the reviewer.

## Result

No additional confirmed must-fix source defect was found in the reviewed M0–M3
changes. One P2 readiness defect, first identified by the integration lead during
review, is independently reproduced in the candidate wheel and verified fixed in
current source. Final artifacts must be rebuilt and that artifact checked again.
This is a bounded engineering review, not a claim that every possible defect has
been excluded or that the incomplete acceptance gates below have passed.

## Confirmed finding and disposition

### P2 — Candidate doctor reports compatibility without event-envelope support

- Location: `packages/eva-workflow-sdk/src/eva_workflow_sdk/doctor.py:74–78`;
  candidate wheel member `eva_workflow_sdk/doctor.py`, compatibility expression.
- Reproduction: return authenticated capabilities with matching runtime version
  `0.8.0`, workflow versions `[1,2,3]`, release-contract versions `[1]`, and
  `event_envelope_versions: []`. Call `live_readiness` with no requested release.
- Observed candidate behavior: `capabilities` is `compatible` and readiness can
  succeed even though the runtime does not support the M3 event contract.
- Impact: a consumer relying on doctor can incorrectly proceed to event APIs
  against an incompatible runtime. No execution or authorization bypass was found.
- Disposition: current source requires event-envelope v1 and includes advertised
  event versions in its report. The new focused regression fails against the
  extracted candidate wheel (`compatible` versus expected `incompatible`) and
  passes against current source. Rebuild/recheck of final package remains pending.

## Review coverage

Read workstation instructions, the implementation plan, shared DX contract,
progress/handoff records, DESIGN.md, relevant UX-CONTRACT.md sections, and the
baseline-to-current changes and corresponding implementation files. Focus included:

- Immutable release reads, canonical integrity, pinned operation definitions,
  generated manifests/types, runtime input/output validation, branch selection,
  retained request keys, and read-only reopening.
- Approval records, exact proposal/result matching, independent reviewer and
  server-owned permission checks, stale/expired review handling, and preserved
  completed-but-unapproved legacy behavior.
- Python/TypeScript generated worker intent claims, explicit replay, accepted
  run-ID persistence, completed-result effect deduplication, and project recipes.
- Release compatibility classification, closed payload schemas, lock verification,
  CLI error/exit behavior, redacted inspection, readiness, simulation and offline
  OpenAPI documentation.
- Run event persistence in the same document transaction as state changes,
  scoped restart-stable HMAC cursors, retention/expiry, page continuity and
  identity, authorization before cursor parsing, and marked historical snapshots.
- Per-consumer event checkpoint compare-and-update, whole-page effects/cursor
  transactions, rollback and replay, duplicate IDs, gaps, and explicit expiry
  reconciliation without workflow resubmission.
- Opt-in telemetry allowlists, absent provider/exporter configuration, exception
  isolation, and separation of operational metadata from execution evidence.
- Workbench explicit release selection/submission/replay, generated archive
  checks, centralized hash routing, draft/review state preservation, and available
  UI/build evidence. No visual or browser behavior was newly qualified here.

No missing functional M0–M3 deliverable was identified within those reviewed
paths. Production webhook delivery, cloud connectors, enterprise authentication,
distributed workers, and additional framework scaffolds remain explicitly outside
this scope.

## Independent artifact and execution checks

Candidate input: `provenance/developer-experience/m3/packages-candidate`, with
`ui-candidate` and their manifests. Artifacts were extracted into a new temporary
directory; the existing accepted SDK distribution directories were not used as
the candidate implementation.

| Check actually performed | Result |
| --- | --- |
| Recompute hashes of all five wheel/sdist/tarball artifacts against build manifest | All match |
| Compare recorded source/UI hashes to current files | Only expected doctor.py fix differs |
| Compare extracted SDK wheel modules/templates with source | Only expected doctor.py fix differs |
| Compare extracted developer-wheel runtime Python files with source | All match |
| Focused M1/M2/M3 Python, runtime release/events, and project tests against extracted candidate SDK | 59 passed; 3 doctor tests deliberately deselected |
| DX release/events/simulation TypeScript tests copied beside extracted tarball dist | 21 passed |
| Generate fresh Python and TypeScript projects using extracted candidate SDK | 13 and 14 files generated respectively |
| Execute fresh generated Python project unit tests | 2 passed |
| Execute fresh generated TypeScript project tests against extracted tarball | 2 passed |
| New event-capability doctor regression against extracted candidate wheel | Fails as expected, reproducing finding |
| Same doctor regression against updated source | 1 passed |

The focused Python command selected `test_dx_python_m1.py`,
`test_dx_python_m2.py`, `test_dx_python_m3.py`, `test_dx_runtime_release.py`,
`test_dx_runtime_events.py`, and `test_dx_consumer_project.py`, with `-k 'not
doctor'`. Tests use synthetic transports and the repository's network prohibition.
Runtime modules used by those tests are byte-identical to the extracted candidate
developer wheel. The independent checks do not substitute for a fresh complete
installation or real HTTP acceptance.

The wider source suite, installed exact-CLI consumer rehearsals, parity corpora,
and original crash/approval demos were assessed from their code and preserved
logs; their full reported counts were not independently rerun by this reviewer.
The existing verification record correctly distinguishes injected ASGI/stdin
transports from real HTTP. The lead reports 373 integrated Python tests after the
doctor fix; that total is lead-run evidence, not an independent rerun.

## Remaining release gates and limitations

- Rebuild final 0.8.0 packages after the doctor change; verify hashes and rerun
  the doctor regression using the actual final wheel. Preserve the candidate
  record rather than silently changing its meaning.
- Complete final package/installed-consumer checks and update the progress and
  handoff milestone status, which still describe M3 as active/pending. Those are
  release bookkeeping tasks, not additional functional findings.
- Real HTTP/new-listener acceptance remains environment-blocked (EPERM).
- Full browser acceptance, current pixel-level visual review, and the two new
  focus-cancellation browser assertions remain incomplete. Historical mocked
  native M1 checks and targeted axe findings do not qualify those gates.
- Unfamiliar-developer usability and timing remain unmeasured.

These outstanding acceptance items should remain explicit in the final handoff;
they are not evidence of confirmed implementation bugs and must not be presented
as completed qualification.

## Focused final-artifact re-review

Completed 12 November 2026 against `packages-final` and `ui-final`. This section
supersedes the pending artifact-fix disposition above; the candidate observations
remain as the historical record.

- All five final artifact SHA256 values match the final build manifest. Every
  recorded final source/UI file hash matches the current corresponding file.
- Candidate-to-final shared source hashes differ only for `doctor.py`; UI artifact
  manifest entries now reference `ui-final`.
- Comparing archive payloads, the SDK wheel changes only `doctor.py` and its wheel
  RECORD; the SDK sdist changes only `doctor.py`. The TypeScript tarball payload
  is unchanged. The developer wheel/sdist changes are the rebuilt UI main script,
  its index reference, and wheel RECORD, with no runtime Python changes.
- The UI rebuild changes minified names and the main asset hash. An AST comparison
  ignoring identifier spelling, while retaining node structure, literals,
  operators and relevant flags, identifies one structural change: the shared
  release-JSON parser now has an optional size argument defaulting to the release
  bound. Candidate UI had the earlier hard-coded bound. The parser's current
  source already contained that change; no new source edit accompanied this final
  rebuild. This is more than an asset filename change, but no additional final
  defect was established. Other UI assets and API-documentation payloads match.
  The lead confirms the candidate UI was built before the final TypeScript freeze,
  while candidate packages and the final UI were built afterward. Consequently,
  the candidate manifest's source hashes alone do not prove that its UI was
  compiled from those exact source bytes. Default parser behavior is unchanged;
  the final rebuild resolves this candidate timing limitation.
- Extracted the final SDK wheel into a new temporary directory and reran
  `test_doctor_rejects_same_version_runtime_without_event_v1` against that actual
  wheel: **1 passed**. The confirmed P2 is **closed in the delivered final artifact**.

No confirmed engineering finding remains open after this focused re-review.
The lead reports the final exact-CLI installed consumer and legacy isolation/
review rehearsals passed; those reruns were not repeated by this reviewer.
Release bookkeeping and the previously documented HTTP, browser, visual and
human-usability qualification limitations remain separate from this conclusion.
