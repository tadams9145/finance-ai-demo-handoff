# Supplier approval: second-team reuse demonstration

This example shows a procurement team building a second human-controlled workflow
without changing Studio's runtime. It reads a fictional supplier profile and
regional checklist, prepares an exact request, waits for an independent reviewer,
and either saves the approved request or stops after rejection. No purchase,
payment, vendor-system update, financial acceptance or external action occurs.

The existing `supplier-review` workflow and its review-pending results remain
unchanged. The new `supplier-approval` workflow uses the **same immutable
`supplier.lookup.v1` and `supplier.policy.v1` operation contracts**. Its approval
packet includes nested profile details, a checklist, required-by date, and budget
as an exact decimal string. The consumer reads evidence only through the public SDK.

## Files and ownership

- `examples/supplier_approval/build_bundle.py`: standalone authoring using only the
  public SDK and Python standard library. It intentionally includes the identical
  supplier connector definitions so another team can copy this one script. A
  regression compares their digests against the existing supplier example.
- `examples/supplier_approval/workflow.bundle.json`: portable synthetic fixtures,
  schema-v3 workflow and four scenarios: two waiting requests, stale source and
  unknown source. The builder refuses to overwrite an existing output file.
- `examples/supplier_approval/consumer.py`: separate application using `Client` and
  `SupplierApproval`. It imports/publishes the example, submits three stable-key
  runs, reviews evidence, records/replays decisions, and traces outcomes.
- `scripts/supplier_approval_demo.py`: trusted disposable host. It owns the local
  database and worker calls; those capabilities are never handed to the consumer.
- `scripts/supplier_approval_package_check.py`: isolated installed-wheel authoring
  check, with optional application execution against an explicitly supplied
  loopback server.

## Rehearse offline without starting a server

From `/Users/tyler.a.adams/Developer/ecolab/eva-workflow-studio-lab`, with the
experiment's already-prepared environment:

```sh
.venv/bin/python -B scripts/supplier_approval_demo.py
.venv/bin/python -B -m studio_lab.developer examples/supplier_approval/workflow.bundle.json
.venv/bin/python -B -m pytest -q -p no:cacheprovider studio_tests/test_supplier_approval.py
```

The host imports the original supplier workflow first, then the new workflow using
the same operation contracts. It verifies:

1. Both normal requests pause; stale information blocks before review.
2. The author and observer cannot approve the proposal.
3. Closing and reopening the disposable runtime retains the exact run, packet and
   source receipts. Synthetic identity codes rotate and are not saved or printed.
4. Approval completes with precisely the reviewed fields and exact decimal strings.
5. Rejection ends without a result.
6. Explicit identical submission and decision replay recovers the same records.
7. Saved result → supplier profile and regional checklist → supplier profile can be
   traced through evidence APIs; the review receipt names the recorded decision.
8. The original supplier workflow's bundle remains identical and its result remains
   review-pending.

An IP/DNS/process guard surrounds the in-process rehearsal. Its temporary database
is removed on completion. This demonstrates a runtime reopen; the separate approval
crash rehearsal covers actual process-exit failure windows.

## Use the application against a foreground Studio

Start a **fresh, isolated** foreground server with `--demo`, as the demo script
describes. Keep its terminal open and use its displayed developer, release-owner,
requester and reviewer fixture codes. The application only accepts an explicit
loopback URL:

```sh
.venv/bin/python examples/supplier_approval/consumer.py http://127.0.0.1:8788 examples/supplier_approval/workflow.bundle.json
```

The four codes are entered at masked prompts in this order: developer, release owner,
requester, reviewer. The server also prints an analyst code, which is not used: the
supplier workflow is not a certified workflow type, so only a developer may build it.
The codes are never command-line arguments or output fields. The developer imports and
publishes the workflow. The release owner approves the data-only fixture operations
and activates the version; that approval is separate from the later independent
review of a supplier request. The requester submits and the reviewer decides.

The consumer uses stable submission/decision keys. Repeating it against the same
unchanged workspace inspects the same runs and decisions. A changed example is
refused rather than overwriting the existing workflow. Use a fresh disposable
workspace for a new rehearsal. A production integration would require real
identity and explicit fixture-admission replacements.

The importable `SupplierApproval` class also accepts a `Client` backed by any
caller-owned transport satisfying the SDK protocol. It never discovers credentials,
opens a database, or calls a worker. Transport timeouts and session lifecycle belong
to the calling application.

## Installed-package proof

Pass a local built SDK wheel from the current pilot release:

```sh
.venv/bin/python -B scripts/supplier_approval_package_check.py --wheel artifacts/sdk/eva_workflow_sdk-0.4.1-py3-none-any.whl
```

This creates a disposable Python environment using an isolated writable uv cache,
installs the wheel offline with `--no-deps`, and copies only five declared dependency
distributions from the existing prepared environment. It verifies that Studio,
LangGraph, FastAPI and EVA Force are absent, then regenerates the same bundle using
the installed SDK in Python isolated mode. Dependency versions and the exact setup
method appear in the JSON report. This is an installed-package isolation check;
it does **not** claim a clean dependency-resolver installation on a new workstation.

The optional `--loopback http://127.0.0.1:8788` runs the copied application too and
reads author/reviewer codes on two stdin lines. It copies the caller's local HTTP
transport dependencies into the disposable environment. Never save those codes in
scripts or place them on the command line. The checker starts no service itself.

## Evidence and limits

Evidence is under `provenance/pilot/supplier-approval/`: the disposable application
rehearsal, four bundle scenarios, two focused tests, typing, lint/format, and
installed SDK **0.4.1** authoring output. All passed with zero guarded attempts.

The independent handoff rehearsal also executed the complete `SupplierApproval`
application in an isolated SDK 0.4.1 child with Studio, FastAPI and LangGraph absent.
Its injected JSON-lines transport forwarded 43 public API requests to the trusted
in-process host. Approval, rejection, stale blockage, exact fields/decimals, receipt
tracing and both replays passed with zero forbidden attempts. See
[installed consumer evidence](provenance/pilot/handoff/supplier-installed-0.4.1.json).
This verifies an installed consumer through the public API boundary; a fresh browser
or HTTP-listener rehearsal is separately reported in the pilot verification.

This proves reuse across two fictional business workflows through shared platform
contracts. It does not qualify real procurement policies, enterprise authorization,
external integrations, or production operational support.
