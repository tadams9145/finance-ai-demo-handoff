# Developer handoff rehearsal

Work from the checkout root in one shell. You need the fixture's locked Python environment. On the prepared workstation, run `uv sync --offline --frozen --extra trusted --group dev`. On a new workstation, obtain the locked dependencies using the [README setup](../README.md#run-locally) first. The primary exercise uses authenticated SDK calls and needs no database inspection tool.

The demos use synthetic caller and gateway credentials on the public API, and an expiring run credential on a separate private worker API. Both applications run through in-process TestClient. See [authentication and private API contracts](../README.md#exercise-authentication-and-the-private-worker-api) for the focused security tests and the remaining connected proof boundary.

## Run both demos and trace the DSR result

```sh
case_dir=$(mktemp -d)
uv run --offline --frozen --extra trusted python qualification/demo.py dsr --inspect --database "$case_dir/dsr.sqlite"
uv run --offline --frozen --extra trusted python qualification/demo.py acr --inspect
```

`--inspect` prints `run`, `evidence` and `history`. The demo reopens its ledger and fetches all three through the public SDK with fresh caller/gateway credentials. Match `run.runId` and `run.evidenceRefs[0]` to `evidence[0].runId` and `receiptRef`. `usedByResult` must be true. Record `invocationId`, `sourceExecutionId`, `operation`, `sourceAsOf` and `capturedAt`. DSR returns USD 97.50.

Read `history.steps` in sequence: accepted, worker lease claimed, source read dispatched, receipt retained, calculation prepared and result saved. A claim reserves an attempt; it does not confirm worker execution. Each step has a run-local sequence, timestamp, code and readable description. ACR returns agreement A, USD 12.00 and pending review, ending with `review_pending`. Each demo prints one source read; inspection adds none. Without `--inspect`, the original saved-view output remains available.

## Diagnose a blocked report

```sh
uv run --offline --frozen --extra trusted python qualification/demo.py dsr-stale --inspect --database "$case_dir/stale.sqlite"
```

Read `run.lifecycle`, `run.reasonCode`, `run.result` and `history.reason`. The final step explains the freshness failure. The evidence has `integrity: verified` but `usedByResult: false`: receipt integrity passed, while financial validation failed. Compare `ageAtCaptureSeconds` (93,600) with `maxSourceAgeSeconds` (86,400), alongside its release and profile digest. This case advances the synthetic clock by one day while the source stays at October 2, 10:00 UTC. The limit comes from the release bound to the run.

A successful reproduction exits 0 and prints a **blocked** lifecycle with reason `stale_source`. The operation performed one read, retained one receipt and published zero results. For a real stale-source incident, the data owner would first verify an updated source watermark and its release eligibility. A fresh authorized run with its own key can then be linked to the original. Preserve the blocked run for audit. A Finance `HOLD` is a separate comparison over a published result, and HTTP 403 describes a denied request.

Each retained file contains one synthetic run. `--database` requires a new file and refuses to overwrite an earlier case. Keep the files through the inspection. Optional operator-only cross-checks remain available with SQLite 3.38+; these expose more diagnostic fields than the public API:

```sh
sqlite3 -readonly -line "$case_dir/dsr.sqlite" < qualification/trace_report.sql
sqlite3 -readonly -line "$case_dir/stale.sqlite" < qualification/diagnose_block.sql
```

For cleanup in the same shell, remove only these two files, then remove the empty directory.

```sh
rm -f -- "${case_dir:?}/dsr.sqlite" "${case_dir:?}/stale.sqlite"
rmdir -- "$case_dir"
```

## Run a second synthetic client

For authenticated inspection, supply an authenticated transport to `PublicClient`. The fixture helper `fixture.public_session(ANALYST)` yields a client and revokes both credentials before transport shutdown. Inside that context:

```python
saved = client.status(run_id)
evidence = client.evidence(run_id, saved.evidence_refs[0])
page = client.history(run_id, limit=50)
while page.next_after is not None:
    page = client.history(run_id, after=page.next_after, limit=50)
```

The routes are `GET /v1/runs/{run_id}/evidence/{receipt_ref}` and `GET /v1/runs/{run_id}/history?after=0&limit=50`. Each page requires current authentication and view permission. `limit` is 1–100; `after` is the last run-local sequence, from 0–1,000,000. Responses use `Cache-Control: no-store` and the SDK keeps no response cache. Missing and wrong-run receipts share a 403 denial; invalid credentials return 401, invalid pagination 422, and unavailable/corrupt retained data a bounded 503. A read completed while authorized may finish its reply; previously disclosed content cannot be recalled.

Evidence contains permitted metadata only: no raw records, source identity, credentials, SQL, storage paths or download URLs. History contains committed records with fixed descriptions; unknown codes receive a generic description. The synthetic view grant covers these metadata fields. Connected field/access policy remains a C12 decision.

The SDK rejects responses for a different requested run/receipt and history pages that skip, repeat or reverse their sequence. `integrity: verified` verifies the retained source payload and invocation binding. The capture timestamp must fall inside the committed dispatch-to-retention interval. That consistency check supports earlier records whose clocks were sampled separately; it cannot detect a timestamp change that remains inside that interval. It is not an independent signature over every metadata field.

For the second application, run:

```sh
uv run --offline --frozen --extra trusted pytest -q tests/contract/test_model_projection.py -k second_enrolled_app
```

The fixture administrator enrolls SECOND and grants another analyst start/view on agreement A only. Both callers use the same public SDK and fixed graph. Reusing the first app's admission key yields a separate run. Inspect the successful A result, denial for the first app's run, denial for B, and rejection of a saved view after revocation. The client supplies its own authenticated transport; the example transport is TestClient and obtains identity through a fixture dependency override. No header containing an actor identity is trusted. A second human developer has yet to execute or accept this exercise.

## Rehearse offline diagnostics

Run these from the same checkout; no database inspection or server is needed:

```sh
uv run --offline --frozen --extra trusted python qualification/diagnostics.py dsr
uv run --offline --frozen --extra trusted python qualification/diagnostics.py acr
uv run --offline --frozen --extra trusted python qualification/diagnostics.py dsr --fail-sink
uv run --offline --frozen --extra trusted python qualification/diagnostics.py acr --fail-sink
```

The normal runs report `export.status: ok` and six DSR or seven ACR diagnostic events. Match each event's `runId` and `profileDigest` within that run. The failure runs report `sink_unavailable`, `after: 0`, `delivered: 0` and `hasMore: true`. Both still report `lifecycle: completed`, one source read and the expected approval state (`not_required` for DSR, `pending` for ACR). Exit 0 means the demonstration completed; inspect `export.status` to determine export success. Each command creates a fresh synthetic run and discards its temporary database and sink afterward.

Mandatory audit writes happen with the protected business transaction; diagnostics delivery happens afterward. A diagnostics incident therefore requires an explicit export retry, not a new source read or business run. The trusted Python helper returns the last acknowledged or explicitly skipped legacy cursor, and a sink must deduplicate by `audit_id` after a lost acknowledgment. Invalid new records stop export; older unstructured rows are counted as legacy gaps. Corrupted metadata or reused audit IDs produce `invalid_record`; unavailable storage or an invalid migration marker produces `source_unavailable`. Both preserve the last safe cursor and send no rejected record to the sink. Preserve the ledger for investigation instead of skipping the failing record. See the [audit contract](../README.md#structured-audit-and-offline-diagnostics) for field and migration limits. This helper is operator-only, not a new public SDK permission.

## Rehearse worker launch and recovery

The original demos above exercise the direct runtime driver. These commands exercise the separate worker-launch contract through the same private API and fixed graphs:

```sh
uv run --offline --frozen --extra trusted python qualification/dispatch.py dsr
uv run --offline --frozen --extra trusted python qualification/dispatch.py acr
uv run --offline --frozen --extra trusted python qualification/dispatch.py dsr --case delayed
uv run --offline --frozen --extra trusted python qualification/dispatch.py dsr --case rejected
uv run --offline --frozen --extra trusted python qualification/dispatch.py dsr --case expired
uv run --offline --frozen --extra trusted python qualification/dispatch.py dsr --case lost-ack
uv run --offline --frozen --extra trusted python qualification/dispatch.py dsr --case unknown-launch
uv run --offline --frozen --extra trusted python qualification/dispatch.py dsr --case source-unknown
```

Every case is also available for `acr`. The commands use a synthetic clock and explicit calls; no waiting service or scheduler starts. Add `--database /absolute/path/to/new.sqlite` to retain a ledger; an existing file is refused. By default the temporary ledger is discarded. All cases exit 0 when the rehearsal completes; inspect `run` and `attempts` for actual outcomes.

| Case | What to verify |
|---|---|
| Default success | `attempts[0].status` is `acknowledged`. DSR saves USD 97.50; ACR saves USD 12.00 with review pending. |
| `delayed` | Explicit delivery reports `executed`; repeating it reports `duplicate`, with no repeated work. |
| `rejected` | First delivery is `rejected`; the immediate second dispatch is `idle`. After simulated lease expiry and reopen, a new epoch completes. |
| `expired` | The delayed launch expires. A fresh epoch completes; the old delivery reports `denied`. |
| `lost-ack` | First delivery reports `outcome_unknown`, but the saved run is completed. The second dispatch is `idle`, duplicate delivery does no work. |
| `unknown-launch` | No worker started before the launch error. Immediate dispatch is `idle`; a fresh fenced attempt completes after lease expiry. |
| `source-unknown` | One source call has an unresolved outcome. Recovery stays `idle`; run remains blocked with `outcome_unknown`, no receipt or result. Do not repeat the read. |

Every case makes exactly one synthetic source read in total. For the successful cases, compare the result and approval state with the original demos. Read `operatorAction`, then match each `attempts[].launch.launchId` to `auditLinks[].launchId` and its `runId` to `run.runId`. `auditLinks` is a trusted rehearsal projection of opaque audit IDs, launch IDs and codes, not a new public API. The authenticated `history` explains `launch_reserved`, `worker_started`, acknowledgment/rejection and any lease recovery. The normal launch adds three steps, giving nine for DSR and ten for ACR. The complete saved business status remains authoritative; launch acknowledgment alone cannot establish success.

After a real unresolved source outcome, preserve the original run and require approved source reconciliation. The fixture does not invent a provider execution result. The [launch contract](../README.md#worker-launch-and-recovery) states the remaining platform and identity boundaries.

`claimed` means a lease was reserved; `worker_started` means a start was authorized, and the saved result establishes business completion. Late acknowledgments remain linked to the original launch epoch. Diagnostics stops on a missing or inconsistent launch binding rather than attributing a replacement worker's evidence to it. Keep the retained history intact when investigating such a record.

Compatibility note: the pre-review retained `source-unknown` examples have an acknowledgment with the wrong launch epoch. Corrected diagnostics flags that historical record as `invalid_record` after six exported events (`after: 6`). The blocked business outcome remains valid. Preserve those files as evidence; newly generated examples have the corrected linkage and export all seven events.

## Runtime and recovery

1. Run `POST /v1/runs` with an idempotency key. The API persists the run and dispatch intent in one SQLite transaction. Acknowledgment follows commit. Identical inputs replay the existing ID. Corrections use a fresh key and an authorized prior-run link.
2. The fixture driver claims an epoch, issues an opaque credential bounded by that lease/deadline, and invokes a finite LangGraph with the private HTTP client. Only read, calculate and publish routes exist on the worker application. Authentication checks the credential, and the runtime rechecks current grants, phase and lease before effects. The broker reserves its budget, forms immutable query parameters, and records evidence. Trusted rules inspect source metadata and use one calculation authority. The graph sees receipt references.
3. Read status and result with `GET /v1/runs/{id}`; inspect returned receipts through the evidence route and page through readable history. Every read rechecks current credentials, application, release and view grant. Cancel through `POST /v1/runs/{id}/cancel`.
4. For pricing, fetch the exact packet via `GET /v1/proposals/{id}/review-packets/{version}`. Submit version, served digest, decision, reason and key to `POST /v1/proposals/{id}/decisions` as the entitled independent reviewer. Inspect the updated review state through the status route.
5. After a lost public admission or decision acknowledgment, retry that request with the same key. For launch acknowledgment uncertainty, inspect saved business state and follow the launch rehearsal above; do not immediately relaunch. On process loss reopen the same file, then manually drain after the prior lease expires. The recovery tests advance the injected clock. Session credentials are discarded on reopen, and a replacement attempt receives a fresh credential and epoch. A known retained read is reusable. A dispatched call without a verifiable receipt holds the affected run. Operators must resolve uncertain source history through the future approved source binding. Never release a value by guessing it or by silently repeating the read.
6. Quarantine a fixture release via the trusted administrator interface and verify denial. Restore only a known reviewed binding. The fixture does not expose release or grant administration to public callers. Preserve original evidence and use a reviewed new profile ID for changed configuration.

The complete API schema is available from the in-process FastAPI app via `fixture.app.openapi()`. Do not expose this fixture as a network service. This checkout has no remote, production authentication, licensed query, provider identity, infrastructure configuration or persistent service.
