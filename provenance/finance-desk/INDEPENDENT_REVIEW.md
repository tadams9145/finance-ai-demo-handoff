# Independent release review

Reviewer: GPT-6 Astra, high reasoning effort, read-only. Implementation: GPT-6.1 Sol agents with separate ownership; lead integrated and personally reviewed the changes. No reviewer edited source or used network/browser/workstation mutation.

## Findings and resolution

Initial independent review covered application authority/session isolation, durable intent and decision replay, exact approved-result consumption, transactional handoff uniqueness, event cursors/reconciliation, standalone packaging, visual typed authoring and UI recovery. It found no confirmed material defect in those paths.

The lead's additional exact-generated-client parity test then found that TypeScript discarded parsed numeric categories before validating integer inputs. `3.0` and `3e0` passed TypeScript but failed Python/Studio. The failed r2 assertion is preserved in `generated-parity-r2-failure.json`; it was not relaxed.

A focused Sol fix preserved numeric categories in closed-data validation, defensive snapshots and run/submission encoding. Existing canonical digest behavior, normal object order/Unicode encoding and request-size limits were retained. SDK packages were coordinated to 0.8.1. Both new numeric regression tests fail against the earlier source. Astra independently reviewed the correction and reran 12 freshly compiled release-client tests successfully.

Lead integration review also resolved first-reviewer queue discovery, replacement keys while decision intent remains unresolved, and inclusion of the complete verified decision in local handoffs. The installed consumer scenarios cover those paths.

## Final r3 verdict

No confirmed P0/P1/P2 finding. The numeric-token defect is closed in the **shipped** TypeScript archive, not only source.

Astra independently verified:

- All 39 recorded Finance source hashes and 146 SDK source hashes match current files.
- All 46 manifest-listed project files, five SDK archives and the distributable tarball match recorded SHA-256 values.
- Live project and archive contain exactly the expected 47 files including the manifest, with matching bytes.
- Delivered SDK/dev wheels and TypeScript archive exactly match the 0.8.1 build.
- Both generated clients exactly match generation from the delivered immutable contract.
- SQLite seed integrity passes.
- All 12 release SDK tests pass against modules loaded directly from the shipped TypeScript tarball, including integer decimal/exponent rejection and valid float preservation through snapshotting and submission.
- The r3 installed-consumer report binds to the exact project manifest, generated Python hash, release ID and release digest, and records twelve successful ASGI scenarios plus byte-matched compiled assets.

A task-created bytecode cache from the parity helper was noticed during review, removed from the live artifact directory, and prevented in future helper runs. It was never in the shipped archive. Final expected-file checks passed.

## Qualification limits

Qualification is offline/in-process. Live HTTP transport, browser execution, keyboard/focus behavior, accessibility/axe, viewport inspection and a human walkthrough remain deferred or unmeasured. The Desk strict static auditor stalled in its JSX parser and was interrupted; it is not a pass. Static component rendering and served asset equality do not establish browser behavior. These limits remain despite the absence of confirmed code findings.
