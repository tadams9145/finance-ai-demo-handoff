# Independent pilot handoff rehearsal

This review began with `MILESTONE2B_HANDOFF.md`, `SDK_HANDOFF.md`, the package
READMEs, and the workstation restrictions, before reading implementation files.
All data were synthetic. The original fixture, existing databases, default UI,
and user-owned services were left unchanged.

## First-pass handoff result

The current task sandbox refused the documented foreground loopback startup:

```sh
.venv/bin/python -m studio_lab.server --port 8805 \
  --database /tmp/eva-pilot-handoff.LvGKEe/workspace.sqlite \
  --ui-directory provenance/milestone2b/ui --review-fixtures
```

Working directory: `/Users/tyler.a.adams/Developer/ecolab/eva-workflow-studio-lab`.
Port 8805 was free before the attempt. Binding `127.0.0.1:8805` failed with
`PermissionError: [Errno 1] Operation not permitted`. No server was left running.
The attempted database was newly created for this review; no existing database
was opened. No elevation or alternative networking mechanism was attempted.

The default-cache `uv venv --offline` and `uv pip install --offline` commands also
failed because the sandbox could not open
`~/.cache/uv/sdists-v9/.git`. This is a current environment restriction, not evidence
that the preserved earlier browser/installation reports were false. The live
HTTP handoff and browser acceptance could not be newly qualified in this task.

## Installed package fallback

With an explicit writable temporary uv cache, a new Python 3.12 environment and
`uv pip install --offline --no-deps`, the delivered **0.4.0 wheel** installed.
Only its five Pydantic dependency distributions were copied from the existing
locked environment. Exact versions are in
[`consumer-dependencies.json`](provenance/pilot/handoff/consumer-dependencies.json).
This is an installed-wheel consumer check with locally supplied dependencies,
not a clean dependency-resolution/cache-availability test.

A child interpreter in isolated mode imported the installed SDK, with Studio,
FastAPI and LangGraph absent. Its caller-owned JSON-lines transport forwarded
public API requests to a disposable host-owned in-process `TestClient`. The host
owned worker execution and its temporary database. The consumer never accessed
the database. Python guards rejected networking, DNS and subprocess attempts
inside the consumer and runtime host; the host created its one controlled
consumer child before installing its guard.

The **0.4.0 TypeScript tarball** also installed into a disposable application with
npm offline flags, a new writable cache, disabled install scripts, and no audit
or funding requests. Its installed client used the same JSON-lines public API
transport. The runtime host guard recorded zero forbidden attempts. This check
does not represent browser or HTTP-server transport qualification.

Both installed SDKs passed these end-to-end checks:

- Author submits and reaches `awaiting_review`, with no saved result.
- Author decision receives 403.
- Reviewer approves the exact immutable packet.
- Identical decision replay returns the same decision.
- Approved run completes with fields equal to the reviewed proposal.
- Rejection is terminal without a result.
- Stale-source run blocks without a result.
- Saved result traces through model and source receipts; the review receipt binds
  the recorded decision.

Each used **22 public API requests**. Reports:
[`installed-0.4.0.json`](provenance/pilot/handoff/installed-0.4.0.json) and
[`typescript-installed-0.4.0.json`](provenance/pilot/handoff/typescript-installed-0.4.0.json).
The retained `installed_consumer.py`, `installed_consumer.mjs`, and
`installed_consumer_host.py` in that directory reproduce the transport checks.
No fixture access code is stored in evidence.

## Fresh guarded runtime and baseline checks

| Check | Fresh result | Evidence |
|---|---|---|
| Actual approval process termination/recovery | Six windows recovered; rejection also passed | `provenance/pilot/handoff/approval-demo-final.json` |
| Existing actual process recovery | Five cases passed | `provenance/pilot/handoff/recovery-demo-final.json` |
| Preserved financial suite | 489 passed, 22 existing dependency deprecation warnings | `provenance/pilot/handoff/baseline-tests.txt` |
| Original/copy preservation | 105 + 105 files unchanged, original Git status unchanged | `provenance/pilot/handoff/preservation.json` |
| Financial release inputs | 94 match | `provenance/pilot/handoff/release-inputs.txt` |

The crash demos were repeated after final runtime integration and passed again.
They ran their original guarded child interpreters against newly
created temporary databases. The six approval seams were packet commit, native
interrupt save, waiting-state save, decision commit, native resume save, and
review-receipt commit. Existing user databases were not used.

## Final 0.4.1 package acceptance

After the root integration declared the corrected runtime and SDK artifacts final,
I upgraded the disposable consumers to the **0.4.1 wheel and TypeScript tarball**
and repeated both public API journeys. Both passed, again with 22 API requests
per consumer. The Python dependency-copy qualification described above still applies.

I also imported the new supplier team's `SupplierApproval` application into the
isolated installed-Python-SDK process and exercised its public SDK methods through
the same caller-owned transport. Studio, FastAPI and LangGraph remained absent
from that consumer. **43 public API requests passed**, covering installation of
its portable bundle, independent approval, rejection, stale blocking, exact
reviewed fields, preserved decimal strings, result/source/policy/review receipt
tracing, and both submission and decision replay. Consumer and runtime-host guards
recorded zero forbidden attempts. No runtime modifications were needed for this
second business process.

- [Python 0.4.1 service approval](provenance/pilot/handoff/installed-0.4.1.json)
- [TypeScript 0.4.1 service approval](provenance/pilot/handoff/typescript-installed-0.4.1.json)
- [Installed 0.4.1 supplier application](provenance/pilot/handoff/supplier-installed-0.4.1.json)
- [Exact consumed artifact checksums](provenance/pilot/handoff/final-consumed-artifacts.json)

The installed supplier harness is `installed_supplier_consumer.py`; invoke the
host with `--supplier <isolated-python>`. The host owns all runtime activity and
temporary database setup; application consumers access only public API routes.
The disposable environments and failed-start database were removed after checks.

## Acceptance boundary

The final 0.4.1 SDK artifacts pass the offline API consumer checks above;
the preserved 0.4.0 artifacts were also exercised successfully before the upgrade. A fresh live HTTP/browser rehearsal remains environment-blocked and must
be reported as such. Enterprise identity, real integrations, signatures, real
model quality and Finance acceptance remain outside this synthetic pilot.
