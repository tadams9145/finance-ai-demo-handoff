# Pilot runtime and approval review

11 November 2026 · synthetic, offline EVA Workflow Studio experiment

## Result

Independent review of the Milestone 2B runtime found and corrected one medium-severity
recovery-budget defect. No unresolved findings remain from this scoped review.
This qualifies the tested local behavior; it is not an enterprise security assessment,
live-connector qualification, deployment approval, or Finance acceptance.

The review followed `MILESTONE2B_HANDOFF.md`, its verification report, the earlier
Milestone 2A independent review, and the workstation safety restrictions. It examined
the review transaction boundary, API session/CSRF permissions, native pause/continuation,
JSON checkpoint storage, worker ownership, exact-proposal publication and recovery.

## Finding reproduced before correction

**Medium: approval could exceed the total worker-claim budget.** A run interrupted
after claiming work five times could recover on its sixth claim and pause for review.
Approving the packet then queued a continuation; `work_next()` claimed it a seventh
time and published an approved result despite the declared six-claim limit. The
result also exceeded the SDK's valid execution-attempt bound.

The reproduction uses five interruption/reopen cycles of a disposable database,
then an ordinary review and continuation. It does not edit stored run counters.
The fail-first assertion observed `completed` where the bounded contract requires
`blocked`: [fail-first evidence](provenance/pilot/runtime-review/fail-first.txt).

The worker now checks the total claim budget before claiming any queued/recovering
run. An exhausted continuation becomes `blocked` with `recovery_limit`, preserves
the recorded decision and source receipts, keeps attempt six, and commits no review
or result receipt. This is independent of whether the recorded action was approval
or rejection. A recorded decision is distinct from successful continuation.

## Independent regression coverage

`studio_tests/test_pilot_runtime_review.py` adds seven cases:

- Approval and rejection both complete when continuation uses the final allowed claim.
- Approval and rejection both block when continuation would require a seventh claim.
- Revoking the submitter's submit permission after approval blocks continuation.
- Revoking that permission immediately before result commit blocks publication while
  retaining the approved decision and existing evidence.
- A completed approved result remains historical evidence after later expiry and
  reviewer revocation.

The review also checked existing tests for exact packet matching, self-approval
prevention, workspace separation, CSRF, conflicting/concurrent decisions, immutable
release bindings, reviewer revocation, stale evidence, transaction rollback, corrupt
review isolation, obsolete workers and exclusion of proposal/reason text from graph
control records. No public checkpoint, worker-resume or permission-editing route exists.

## Verification

- **69 passed** across the new independent cases, approval tests and durable tests:
  [test output](provenance/pilot/runtime-review/corrected-tests.txt).
- Strict typing passed for the five reviewed runtime modules:
  [type output](provenance/pilot/runtime-review/typecheck.txt).
- Ruff lint and formatting passed for the changed runtime and new regression file.
- **6/6 actual approval process-exit windows recovered**, with the same run/packet
  and retained receipts, plus terminal rejection without a result. The existing
  `scripts/approval_demo.py` supervised disposable guarded children; all finished:
  [crash rehearsal](provenance/pilot/runtime-review/approval-crashes.json).
- The original fixture and existing user databases were not opened by this review.
  Tests use only temporary synthetic databases under the existing IP/DNS/process
  guard. No local server, OS service, downloaded dependency, external endpoint or
  real credential was used.

Commands from the experiment directory:

```sh
PYTHONDONTWRITEBYTECODE=1 .venv/bin/python -B -m pytest -q -p no:cacheprovider \
  studio_tests/test_pilot_runtime_review.py studio_tests/test_reviews.py studio_tests/test_durable.py
.venv/bin/mypy studio_lab/runtime.py studio_lab/reviews.py studio_lab/graph.py \
  studio_lab/checkpoints.py studio_lab/api.py
.venv/bin/ruff check studio_lab/runtime.py studio_tests/test_pilot_runtime_review.py
.venv/bin/ruff format --check studio_lab/runtime.py studio_tests/test_pilot_runtime_review.py
```

Historical Milestone 2B evidence remains unchanged. The final pilot's aggregate
checks, browser rehearsal and installed-package acceptance are recorded separately.
