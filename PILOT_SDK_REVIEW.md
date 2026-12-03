# Independent pilot SDK review

This review inspected the Python and TypeScript SDK 0.4.0 decision, review,
run-state and receipt boundaries, reproduced the findings against the preserved
0.4.0 packages, and corrected them in 0.4.1. It covers the synthetic offline pilot;
it does not qualify enterprise authentication, live providers or production use.

## Findings and corrections

| Finding | Severity and impact | Correction |
| --- | --- | --- |
| Both SDKs accepted a completed run whose result was still review-pending while its approval summary said pending, rejected, expired, or approved. | Medium: a caller could present an internally contradictory response as a completed reviewed outcome. The trusted runtime was not shown to publish such a result. | A completed run carrying review metadata must pair an approved summary with an approved result. Legacy completed results without review metadata remain readable. |
| Caller-owned decision objects could change during transport. Response validation and error replay keys then used the modified object instead of the dispatched action. Python also sent a previously validated model after its reason had been mutated into an invalid value. | Medium: a valid acknowledgement could be rejected, or a lost acknowledgement could expose the wrong key for explicit replay. | Both clients snapshot the decision before dispatch. Python revalidates mutable models; TypeScript checks plain JSON before reading request fields. Response binding and ambiguous failures retain the dispatched body and key. |
| TypeScript string coercion admitted array-valued pending status, rejected decision action, and some approval summaries. | Low: malformed transport responses could violate the declared typed contract. | Review status and action checks require exact string values; run approval summaries are also strict. |
| TypeScript accepted a decision timestamp without a timezone when the local interpretation fell within packet lifetime. | Low: the same record could have different time meaning on another workstation. | Decision timestamps require an explicit timezone, matching Python's rule. |

The new tests reproduced eight Python failures and five TypeScript failures when
run against the original 0.4.0 artifacts. The compatibility case remained passing.
Those artifacts were read from disposable directories and were not modified.

## Verification

| Check | Result | Evidence |
| --- | --- | --- |
| Preserved Python 0.4.0 against new regression suite | 8 failed, 1 passed, as expected before fixes | `provenance/pilot/sdk-review/python-040-regression-proof.txt` |
| Preserved TypeScript 0.4.0 against expanded client suite | 5 failed, original 17 passed | `provenance/pilot/sdk-review/typescript-040-regression-proof.txt` |
| Corrected Python pilot, prior SDK review, approval and foundation tests | 99 passed, including 9 new pilot cases | `provenance/pilot/sdk-review/python-corrected.txt` |
| Corrected TypeScript contracts | 22 passed | `provenance/pilot/sdk-review/typescript-corrected.txt` |
| Strict Python typing | 8 SDK source files passed | `provenance/pilot/sdk-review/mypy.txt` |
| Python lint and formatting | Passed | `provenance/pilot/sdk-review/ruff.txt`, `format.txt` |
| TypeScript compilation | Passed with installed local compiler | `studio-ui/node_modules/.bin/tsc -p packages/eva-workflow-client/tsconfig.json` |

Python tests use the existing IP/DNS/child-process audit guard. TypeScript tests
inject local in-memory transports. No server, existing database or user service
was accessed. Package reproduction read the preserved archives into temporary
directories and removed those directories afterward. No dependency download was
performed. This review did not repeat the installed-package browser handoff;
the final pilot qualification records that separate evidence.

## Compatibility and release

Both SDK packages are versioned 0.4.1. The patch changes client validation and
documentation without adding a wire schema or database migration. Historical
0.4.0 packages and milestone evidence remain unchanged. The package READMEs and
Python changelog now distinguish available durable review from deferred production
features and identify the TypeScript hash-verification limitation explicitly.

No unresolved critical or high-severity finding was identified in this review's
scope. Python verifies packet and receipt payload hashes; TypeScript validates
identities, declared integrity and state bindings but still relies on the trusted
service for cryptographic digest verification. Neither client signs approvals.
Transport lifecycle, cookies and timeouts remain caller-owned. There are no
automatic decision retries, and restarting an application does not grant permission
to create a replacement decision or run.
