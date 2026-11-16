# Independent ACR implementation review

16 November 2026. GPT-6 Astra, high reasoning effort, read-only review followed by
focused re-review. The reviewer made no competing implementation edits.

Final finding status: **no unresolved confirmed source or artifact findings**.
This supports technical acceptance within the bounded synthetic scope; full A5
qualification and Finance acceptance remain incomplete.

Reviewed project: `build/finance-acr-business-20261116-r2/project`.
Release `rel_c496bde01d3b4c939a69c5f9`, digest
`42ee3f2af2d104284510806059e4cd4a747595c9d9da73c607f138c033ce1037`.
Project manifest SHA-256:
`40dc163dd3b6769c76ce38c7a0d32b33495ab2ce2e19289eda9a73a2f7c8e406`.

| Severity | Finding or actionable correction | Verified resolution |
| --- | --- | --- |
| P1 | Desk cached dossiers remained readable after Finance division access was revoked | Common trusted Finance read gate protects local business routes. Revocation tests cover summaries, pending details, intents, releases and recovery. Accepted decision replay also rechecks Studio approval-level authority. |
| P2 | Both SDKs accepted incomplete successful acknowledgements | Strict nested wire validation and bound release/run/review proof. Invalid acknowledgement remains unknown with the original key. |
| P2 | Historical source-update replay could label an obsolete disposition current | Current eligibility and source freshness recomputed; superseded current-run pointer cleared. |
| P2 | Downstream reports lacked generation correlation after same-revision changes | Generation/current fields and historical UI labels added. |
| P2 | Pending review could display fresh evidence after source expiry | Conservative server-Date/monotonic deadline, action gating and dispatch-time recheck. |
| P2 | Cursor reconciliation retained stale case status and event sequence defaults | Explicit case reload and event-write gating until case/event snapshot agreement. |
| P3 | Packaged business guide had an absent bundle link and repository-only commands | Standalone bundle link, example-loading guidance and packaged contract/hash instructions. |

Independent checks performed: 58 runtime/control/domain tests, 24 corrected Desk/SDK
tests and 18 final Desk component tests passed. The original malformed-claim
reproduction now yields invalid_response/unknown with the original key. All 65
project file hashes matched. Python/TypeScript generated clients exactly regenerate
from the shipped contract. Read-only seed inspection found no runs/cases/claims and
verified release/evaluator/policy pins. Reviewed wheel modules match source; final
r2 product wheels are unchanged from inspected r1 wheels.

The reviewer read the final 987-pass Python result and exact installed-consumer/live
HTTP reports and checked their artifact identities. See
`provenance/finance-acr-business/consumer-installed.json`, `consumer-live.json`,
`python-integration-final.txt` and the build manifests. Earlier failed attempts are
retained. Owned HTTP listeners were stopped and their ports verified closed.

Remaining gates: actual browser interaction, keyboard/focus, desktop/laptop/narrow
viewport inspection, accessibility scans and screenshots; the retained JSX audit
parser gap; human usability and Finance-owner acceptance. No live integration,
posting, enterprise identity or distributed-worker qualification is established.
Installed dependencies are qualified only for the recorded macOS arm64/Python 3.12
platform. Demonstration policy, roles, routing and documents are fictional.

Post-build formatting provenance: the executed builder is archived verbatim at
`provenance/finance-acr-business/build_finance_desk.executed-r2.py`. Ruff subsequently
joined one string-concatenation expression onto one line in the maintained builder.
Its AST is identical; hashes and the exact delta are recorded in
`builder-format-equivalence.json`. Product sources and accepted artifacts did not
change. This is the sole documented builder-source fingerprint difference.
The reviewer independently confirmed that equivalence and unchanged artifact
hashes in a focused acceptance addendum; prior conclusions remain unchanged.
