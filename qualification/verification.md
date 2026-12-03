# Local verification

## Independent worker-launch review · November 10, 2026

A fresh `gpt-6.1-sol` agent with high reasoning first used only README and onboarding, without source or database inspection. It independently ran 17 CLI cases: the three original inspection demos and all seven launch cases for both workflows. It traced DSR USD 97.50 to its verified receipt, checked ACR USD 12.00 pending review, and diagnosed stale DSR at 93,600 seconds versus 86,400 allowed. All cases made one source read. It then reviewed implementation and authored 16 guarded adversarial cases; ten cases reproduced implementation gaps across the baseline probes. The principal fixed the code, and the reviewer rechecked it.

| Finding | Correction |
|---|---|
| A late acknowledgment/rejection for epoch 1 could inherit epoch 3 and the replacement worker's invocation/receipt. | Bind launch audit to the referenced retained launch epoch; omit invocation/receipt references on new launch observations. |
| Lease expiry during audit insertion or while a SQLite reader blocked commit still allowed adapter/runner execution. | Use exclusive reservation/start transactions, validate after lock acquisition and immediately before commit, and roll back expired authorization. |
| Validation-bypassing model copies carried undeclared fields that serialization silently discarded. | Require exact concrete request/acknowledgment models with the full declared field set before normalization. Invalid requests are denied; invalid acknowledgments are unknown. |
| Adapter mutation of its request object contaminated the dispatcher result with a synthetic private marker. | Pass the adapter a separate envelope copy and retain the canonical reservation privately. This is object-data isolation, not arbitrary in-process code isolation. |
| Diagnostics accepted nonexistent launch IDs or mismatched launch epochs. | Check audit launch/run/epoch/workflow/release/profile against the independently retained launch row and strict envelope. Stop at inconsistent records without advancing past them. |
| History described a lease claim as worker execution; recovery prose conflated public-request and launch acknowledgments. | Explain claim, authorized start and saved business completion separately; limit same-key retry instructions to public admission/decision requests. |

The final independent focus passed **115 tests**, including all **16 reviewer probes**. These cover late replies, exact envelope shape, a real SQLite-reader lock race, lease expiry at the commit boundary, corrupted launch references, acknowledgment failure after four committed transitions, a rejection racing an authorized start, and recovery after receipt retention without repeating the source read. Synthetic private markers did not escape the tested result, log or output boundaries after correction. The reviewer reran all 17 written CLI cases after correction and reported no remaining scoped blocking finding.

The full offline suite passed **489 tests in 24.20 seconds**, retaining the 22 existing dependency warnings. Ruff format/check passed across 88 Python files, strict mypy across 49 source/qualification files, and `git diff --check` passed. Network/DNS/child-process guards observed no prohibited attempts. The release snapshot contains **94 inputs** after reviewing four changed trusted-source paths and the new independent test file; contracts, SDK, graphs, dependencies, migrations and the 21-entry worker archive inputs remain unchanged.

Compatibility was checked against all 14 actual retained pre-fix schema-7 launch ledgers. Each reopened without source calls and remained byte-for-byte unchanged. Twelve exported fully, preserving ten historical launch receipt references. Both prior `source-unknown` ledgers contain the old acknowledgment misattribution (audit epoch 2, referenced launch epoch 1). Each now returns `invalid_record` after six accepted records, leaving the safe cursor at 6. Their business runs remain blocked with no receipt/result. Fresh corrected DSR and ACR source-unknown runs export all seven records and remain blocked. No historical evidence was rewritten to make export appear successful.

The [handoff](onboarding.md#rehearse-worker-launch-and-recovery) and README explain these distinctions. Parent snapshots and aggregate logs are in `../tmp/launch-review-8n05jh_1`; independent baseline/fixed probes, handoff output and retained-ledger comparisons are in `../tmp/independent-launch-review.bDe6B0mG`. This is local synthetic evidence; launcher/artifact identity, transport isolation, coordinated storage tampering and human/connected acceptance remain outside this review. No servers, real credentials, external services or uploads were used.

## Worker-launch contract and offline recovery · November 10, 2026

The new explicit path is `Fixture.dispatch_one()` with a trusted `Launcher` adapter. It reuses the existing persisted intent, lease, epoch, deadline, attempt limits and source invocation ledger. Schema 7 adds a launch reservation and delivery/start state. No provider call occurs before reservation commits; a claim-to-reservation crash consumes the lease but cannot launch a job. Worker start is an audited compare-and-set on the exact retained launch envelope, followed by a fresh private API session. Public and private HTTP applications expose no launch or token-issuance endpoint.

The safe envelope binds launch/run IDs, workflow, epoch, expiry and qualified fixture release/profile. Credentials, raw data, executable commands and destinations are absent. Launch events carry an optional audit `launch_id`; older audit JSON stays readable. Delayed/duplicate delivery, launch rejection and acknowledgment uncertainty are explicit. Recovery never immediately repeats a launch. After lease expiry it fences the old attempt, then applies the existing source-ledger rules: recover when safe, block an unresolved source dispatch, or retain an already completed result.

| Check | Observed result |
|---|---|
| Full offline suite | **473 passed in 24.45 seconds**, including 56 new launch/security/rehearsal cases. The 22 existing dependency warnings remain. Network/DNS/child-process guards observed no prohibited attempts. |
| Failure and security cases | Competing dispatchers, concurrent duplicate delivery, altered run/release/profile/epoch/expiry/workflow/ID, cancellation and revocation before/after start, lease/deadline/attempt limits, ignored/failed audit writes, source-transaction failure, contradictory/malformed/lost acknowledgments and interrupted worker/source calls. Session tokens are absent from persisted launch records, diagnostics and logs and are revoked on failure. |
| Launch rehearsals | Seven cases for each workflow, 14 verified outputs and retained ledgers. Success/recovery yields DSR USD 97.50 or ACR USD 12.00 pending review. Each case makes one source read in total. `source-unknown` remains blocked with no result. |
| Original demos | DSR USD 97.50, ACR USD 12.00 pending review, and stale DSR blocked with no result; each one read. Original receipt inspection and history behavior still pass. |
| Migration | Schema-6 records survive schema 7 unchanged; a new run launches successfully. Earlier v4/v5 simulation tests now remove the later launch table/version when constructing an older schema, preserving their original assertions. |
| Formatting and types | Ruff format/check passed across 87 Python files; strict mypy passed across 49 source/qualification files. `git diff --check` passed. |
| Worker archive | All 21 entries match source. DSR and ACR worker checks pass in the existing offline worker-only environment with trusted services and FastAPI absent. SHA-256: `76d5bedb5d303df0c92129553ddea0f58616f37d8695dd7ff0704ed2d7fa186e`. |
| Release inputs | **93 inputs** after reviewing the exact 13 changed/added code/test paths against the task-start snapshot. Dependencies, financial rules, SDK clients and LangGraph workflows remain unchanged. |

The [handoff](onboarding.md#rehearse-worker-launch-and-recovery) explains delivery status, saved business state, retry limits and launch-to-audit links. It provides eight CLI commands covering all seven DSR cases plus ACR success; the automated rehearsal covers both workflows for all cases. Task-local snapshots, suite logs, outputs, ledgers and the worker archive are retained in `../tmp/launch-contract-aqdsgylc`.

The original direct runtime driver remains available; the new launch rehearsal explicitly exercises the adapter boundary. `acknowledged` means delivery acceptance and `executed` means the runner returned, neither financial success. The release/profile binding is not deployed artifact attestation. One authorized start per attempt is not remote exactly-once execution. Real job identities, artifact binding, transport, source reconciliation and isolation remain separately gated. This trusted launch control is deliberately outside graph state; no new scheduler, queue/outbox, graph saver, cloud adapter, server or background service was introduced. No independent review or human/connected acceptance is claimed for this revision.

## Independent audit and diagnostics review · November 10, 2026

A fresh `gpt-6.1-sol` agent with high reasoning first followed only README and onboarding. Without implementation guidance or database access, it ran all seven documented demo cases, traced the DSR receipt, verified ACR pending review, diagnosed the stale-source block and distinguished diagnostics failure from business failure. It then independently reviewed source and authored adversarial tests. Its first 13 probes reproduced eight failures; the principal implemented corrections, and the reviewer extended and rechecked the final 21-case set.

| Reproduced gap | Correction |
|---|---|
| A silently ignored audit INSERT allowed admission to commit without its audit record. | Check insertion counts and retained event/audit contents before commit; fail with a bounded error and roll back. |
| A failed source invocation could become terminal before its blocked-run audit committed. | Commit invocation failure and the corresponding audit/stop together, preserving epoch and lifecycle fencing. Audit failure retains the unresolved dispatch. |
| Duplicate JSON keys and omitted schema versions were accepted. | Parse retained records with unique fields and require an explicit version. |
| Altered workflow/profile metadata passed export; a private 64-hex canary could masquerade as a profile digest. | Check workflow, release and profile against the retained run, validate its input digest, and reject an epoch beyond the current run. Validate actor/code/outcome consistency. |
| Reused audit IDs silently collapsed distinct records in the sink. | Require canonical IDs, check collisions across pages using an indexed lookup limited to two matches, and reject conflicting sink content. Migration 6 preserves existing IDs. |
| A textual legacy migration marker escaped as an exception. | Validate its type/range inside the bounded source-failure handler before delivery. |

The final independent suite passed **21 tests in 2.71 seconds**, including claim/cancel/receipt/publication rollback, known and unknown source failures, leakage canaries, malformed records, partial delivery/lost acknowledgment, mixed legacy history, reopen retries, index usage and sink execution outside the database transaction. The reviewer reported no remaining blocking finding within the documented local scope.

The full guarded offline suite passed **417 tests in 20.85 seconds**, with the 22 existing dependency warnings. Ruff formatting/lint passed across 82 Python files, strict mypy passed across 46 source/qualification files, and `git diff --check` passed. Network/DNS/child-process guards reported no prohibited attempts. All prior security and API-only handoff regressions passed.

The reviewer reran all seven CLI cases after the fixes: DSR USD 97.50 with six history steps; ACR USD 12.00 pending review with seven; stale DSR blocked at 93,600 seconds versus 86,400 allowed with no result. Each made one source read. Normal diagnostics delivered six/seven records; sink failures delivered none and preserved completed business state. A copy of the actual pre-fix schema-5 DSR database migrated to schema 6 with all six audit JSON values and IDs byte-for-byte unchanged, six successful exports, the same saved result and zero new reads.

The release record contains **87 inputs**, after reviewing eight changed/added code and test paths against the task-start snapshot. All 21 dependency, contract, SDK, worker and graph inputs remain unchanged. Parent snapshots and aggregate logs are in `../tmp/audit-review-6l92mm2e`; independent commands, baseline failures, final probes, handoff outputs and retained-database migration evidence are in `../tmp/audit-independent-review.oFAPYWP8`.

README and onboarding now distinguish delivered counts from unique retained records, include skipped legacy rows in cursor semantics, and explain corruption outcomes. Local consistency checks do not authenticate every plausible historical metadata edit, a replacement unique audit ID, or coordinated changes to SQLite and its migration marker. The review does not qualify tamper-proof storage, remote telemetry or human/connected-environment acceptance. No servers, external services, real credentials or uploads were used.

## Structured audit and offline diagnostics · November 10, 2026

Schema 5 adds typed business audit records alongside the existing event history, in the same transaction as each protected change. Records bind run, release/profile, lease epoch, time, bounded code, actor category and available invocation/receipt IDs. An audit failure rolls back the transaction. Previously dispatched source work still follows the existing outcome-unknown rules. Earlier event rows remain intact; the migration records a legacy boundary rather than inventing structured history. Missing new audit records are export errors, not legacy gaps.

The manually invoked trusted diagnostics helper projects only fixed metadata to a local sink, after its database transaction closes. It has bounded batches and acknowledgment cursors; lost acknowledgments require explicit retry and sink deduplication by audit ID. Source, record and sink failures return bounded statuses without provider text. No exporter is called from the business path, and no route or SDK grants operator export access.

| Check | Observed result |
|---|---|
| Full offline suite | **396 passed in 17.80 seconds**, including 22 new audit/diagnostics cases. The 22 existing dependency warnings remain. The socket/DNS/child-process guards reported no prohibited attempts. |
| Mandatory audit faults | Admission, dispatch, publication and human decision insert failures roll back protected changes; explicit retries recover after the fault is removed. |
| Diagnostics faults and leakage | Source entry/exit failure, corrupt/missing records, sink failure before retention and after lost acknowledgment, partial batches, deduplication, invalid bounds and v4 migration are covered. Private canaries in source metadata, request/review text and exception messages stay out of the diagnostic projection. |
| Existing inspection demos | DSR USD 97.50; ACR USD 12.00 with review pending; each one source read. Stale DSR still blocks with no result and one read. |
| Diagnostics demos | DSR exports six and ACR seven events. Both deliberately failed sinks report `sink_unavailable` while runs remain completed, with one source read and unchanged approval state. |
| Formatting, lint and types | Ruff format/check passed across 81 Python files; strict mypy passed across 46 source/qualification files. `git diff --check` passed. |
| Release inputs | **85 inputs**, reflecting five new files and three changed code/test paths. Dependency, SDK, worker and graph inputs remain unchanged. |

Reproduce using the [diagnostics handoff](onboarding.md#rehearse-offline-diagnostics). Task-local baseline copies, full-suite log and seven demo outputs are retained in `../tmp/audit-diagnostics-ia96syow`. One older corruption test now removes the dependent audit row before deliberately deleting the original event, preserving its missing-evidence scenario with foreign keys enforced.

This is synthetic local qualification. No servers, network exports, real credentials or external services were used. Business-transition audit does not claim complete HTTP/access logging, remote delivery, tamper-proof storage or connected retention/access-policy qualification. `MemorySink` retains deduplication only while that instance exists. No independent-reader or human acceptance is claimed for this revision.

## Independent evidence and history review · November 10, 2026

A fresh `gpt-6.1-sol` agent with high reasoning first used only README and onboarding to run the three `--inspect` demos. Without SQL, database inspection or implementation-source coaching, it traced DSR's USD 97.50 result through receipt/invocation/source execution, verified ACR's USD 12.00 pending review, and diagnosed the stale-source block (93,600 seconds versus 86,400 allowed, no result). Every demo reported one source read. It then reviewed source and authored independent guarded bypass tests; the principal implemented corrections and the agent independently rechecked them.

| Reproduced gap | Correction |
|---|---|
| SDK accepted schema-valid responses for another run/receipt or nested result, and inconsistent history pages. | Bind status/cancel and nested results to the requested run, evidence to run/receipt, and history to run, limit, contiguous sequences and advancing cursor. Reject inside the sanitized parser before response data can enter outward exception frames. |
| A valid-format but corrupted capture timestamp misrepresented source age. | Require capture time inside the committed dispatch-to-retention interval, preserving earlier separately sampled clock values. Missing or malformed audit bounds withhold inspection. |
| Corrupting the retained request subject could select another subject's view grant. | Verify the retained input digest before deriving authorization from its subject in the shared visibility check. |

The final independent focus passed **102 tests**, including **18 new probes**, with no remaining blocking finding in the synthetic scope. The full offline suite passed **374 tests in 16.98 seconds**, retaining the 22 existing dependency warnings. Ruff formatting/lint passed across 77 files, strict mypy passed across 43 source/qualification files, and `git diff --check` passed. The test guard observed no prohibited network/DNS/child-process attempts. All prior DSR/ACR and API-only handoff regressions passed.

All 20 worker archive entries match current source, and the archive ran in the existing offline worker-only dependency environment without trusted services or FastAPI. SHA-256: `57a71101cd02dd095d25aa14ca84b8932835085a8b1e323b74bbdd9e1ddfbb2f`. The release snapshot now records **80 inputs**, after checking the exact four changed/added code and test paths. Task-local evidence is retained in `../tmp/evidence-review-pb6b0hzj` relative to this checkout.

The reviewer explicitly tested the remaining timestamp limitation: an alteration that stays within the committed interval is undetectable. `integrity: verified` applies to the retained source payload digest and invocation binding, not independent authentication of every metadata field. README and onboarding state that boundary. This was a synthetic AI-reader rehearsal and local security review, not human or connected-environment acceptance. No servers, external integrations or real credentials were used.

## Evidence API, SDK and run history · November 10, 2026

The public API now serves permitted evidence metadata and paged committed history. The public SDK exposes both, and `qualification/demo.py --inspect` reopens the saved ledger and traces the run entirely through authenticated SDK calls. The original demo output and operator SQL checks remain supported. No graph, financial rule, database migration, dependency or lock change was required.

Evidence inspection checks the current caller/gateway credentials, enrolled application, release and view grant, then verifies receipt ownership, invocation binding, content digest and source scope. It exposes a fixed metadata projection, never raw source records, credentials or storage URLs. A retained receipt is explicitly distinct from a published financial result. History presents run-local sequences, timestamps and fixed descriptions, with bounded pagination and generic handling of unknown codes. All public responses prohibit caching; every page and saved read rechecks authority.

| Check | Observed result |
|---|---|
| Full offline suite | 356 passed in 16.37 seconds, including all 274 prior tests and 82 added cases. The 22 existing pinned-dependency warnings remain. The socket/DNS/child-process guard observed no prohibited attempts. |
| Focused inspection and handoff suite | 84 passed, covering authenticated tracing, blocked diagnosis, cross-run/app/user denial, revocation and expiry during reads, cache headers, tampered evidence, permitted fields, paging, store failures and malformed SDK responses. |
| Formatting, lint and types | Ruff format/check passed across 76 Python files; strict mypy passed across 43 source and qualification files. `git diff --check` passed. |
| DSR SDK demonstration | USD 97.50; receipt used by the saved result; six readable committed steps. One source read. |
| ACR SDK demonstration | USD 12.00 for A; review pending; seven steps ending with `review_pending`. One source read. |
| Blocked SDK demonstration | `stale_source`; source age 93,600 seconds versus 86,400 allowed. Verified retained receipt, `usedByResult: false`, no published result. One source read. |
| Worker archive | All 20 entries match source. A fresh offline base-dependency environment ran the existing DSR and ACR worker checks with trusted services and FastAPI absent. SHA-256: `47daea6118eaf3e09ef2cc6ce3c86e64d95f6c2566fb7ad173802a140a166473`. |
| Release inputs | 79 inputs recorded after reviewing the exact 10 added/changed code and test paths against the task-start snapshot. |

The [developer handoff](onboarding.md) now uses SDK evidence/history by default and retains SQL as an optional operator cross-check. Automated handoff tests cover all three scenarios; no new independent-reader or human acceptance is claimed for this revision. Reproduce with the [README inspection commands](../README.md#evidence-and-handoff). Task-local evidence is retained at `../tmp/evidence-api-2026-11-10-6dyqmpap` relative to this checkout, including the initial snapshot, full-suite log, demo outputs/ledgers and worker archive.

The synthetic view grant covers only the documented metadata projection. C12 still governs connected field access and retention. A read completed while authorized may finish its reply, and previously disclosed data cannot be recalled. Everything ran in process using synthetic identities and local storage, with no servers, external integrations or telemetry export.

## Independent private API review · November 10, 2026

A fresh `gpt-6.1-sol` agent with high reasoning independently inspected the implementation and authored only `tests/security/test_private_api_independent_review.py`. Its first 14 guarded probes reproduced 11 failures. The principal fixed the implementation, and the reviewer independently added transaction, concurrency and verifier-fault probes before repeating the review. The final review reported no remaining actionable findings within the local synthetic scope.

| Finding | Correction |
|---|---|
| Revoked or expired credentials could authorize effects after initial HTTP authentication, including public admission and private receipt retention/publication. | Each request scopes a credential guard to its database transactions. Verification repeats on entry and immediately before commit. All required credentials share a final validity-time check. Synthetic revocation serializes with commit; source work holds no credential lock. |
| An SQLite reader could delay commit past credential expiry after validation. | Guarded transactions acquire the exclusive SQLite lock before checking credentials. Expiry while waiting denies the operation; expiry after tentative writes rolls them back. |
| Worker credentials remained valid during transport shutdown. | Revoke as the worker scope exits, before transport cleanup, and also on transport startup failure. |
| Duplicate JSON fields were silently resolved, and an arbitrary read key could persist a bearer credential. | Both APIs reject duplicate JSON keys. Private reads accept only the existing fixed `bound-read` key. |
| The SDK accepted unvalidated receipt objects, leaked malformed-mapping exceptions, and retained rejected payloads in traceback locals. | Require plain validated response envelopes and consume raw responses in non-raising helper frames before emitting bounded errors. |
| Verifier cleanup could suppress authorization failure or expose provider exceptions; faulty clocks could escape validation. | Never pass effect exceptions to verifier cleanup. Preserve the original failure, bound provider/clock faults, and verify same-key replay after a post-commit cleanup failure without duplicating admission. |

| Check | Observed result |
|---|---|
| Independent re-review | 25 independent cases passed; all security tests plus the worker SDK contract tests passed, 158 total. |
| Full offline suite | 274 passed in 12.50 seconds, including all 249 previous cases. The 22 pinned LangSmith warnings remain. No forbidden network, DNS or child-process attempts under the test guard. |
| Formatting, lint and types | Ruff format/check passed across 72 Python files; strict mypy passed across 41 source and qualification files. `git diff --check` passed. |
| DSR and ACR demos | DSR: USD 97.50, approval not required. ACR: USD 12.00 for A, review pending. Each has one invocation, one retained receipt and one result. |
| Blocked demo | `dsr-stale` remains blocked with `stale_source`, one invocation/receipt and zero results. |
| Worker archive | All 19 entries match source. A fresh offline base-dependency environment ran both worker checks without trusted services, fixture composition or FastAPI. Archive SHA-256: `f0db9ef1ec1f3771ff3a05b95bc1c06b19b28227fcea4abf4aeef19728b6412e`. |
| Release inputs | 75 inputs recorded after reviewing the exact 11 added/changed source and test paths against the review-start snapshot. Dependencies, lock, graph code, financial rules and migrations are unchanged. |

Reproduce with the focused commands in [README](../README.md#exercise-authentication-and-the-private-worker-api) or `uv run --offline --frozen --extra trusted pytest -q`. The committed invocation reservation authorizes dispatch; a receipt committed while authorized may finish its reply. Revocation that wins before receipt commit prevents retaining or returning it. A post-commit verifier cleanup fault can return 503 despite a retained effect; explicit same-key replay resolves that outcome from the ledger. These are local transaction guarantees, not connected authentication or physical isolation qualification.

The local review evidence directory is `../tmp/private-api-independent-review-2026-11-10-p8vywnln` relative to this checkout, containing the pre-review snapshot, initial failing output, final suite output, fresh worker archive and retained demo ledgers. No server, real credentials, external integration or deployment was used. The earlier results below remain historical evidence.

## Private worker API and authentication · November 10, 2026

Both demos now authenticate public caller and gateway identities and run their existing graphs through a separate private API. The dispatcher issues an expiring, run/epoch-scoped synthetic credential. The SDK carries it only in the transport header, while trusted services continue to own grants, phase, receipt validation, calculation, publication and review. The fixture uses an in-memory opaque-token registry and in-process TestClient. No dependency or lock changes, network listeners, external providers or deployed resources were required.

The first new acceptance test failed because the fixture had no authenticated public-header helper. After implementation, 66 added cases cover issuer/audience/kind/time checks, duplicate credentials, spoofed gateway and user headers, run/action limits, stale epochs, current revocation, A-to-B substitution, cross-run receipts, exact-packet decisions, replay, lost responses, malformed transport envelopes and error canaries. Tests use the existing socket/DNS/child-process guard. Runtime unit tests retain their explicit direct-capability and dependency-override helpers. The new demos and authentication checks use credential verification.

| Check | Observed result |
|---|---|
| Full offline suite | 249 passed in 13.57 seconds. The 22 pinned LangSmith warnings remain. Zero forbidden network or child-process attempts under the test guard. |
| Formatter, linter and typing | Ruff format/check passed across 70 Python files. Strict mypy passed across 40 source and qualification files. |
| Existing DSR demo | Completed with USD 97.50, approval not required, one source read and one retained receipt. |
| Existing ACR demo | Completed with USD 12.00 for A, review pending, one source read and one retained receipt. |
| Retained blocked demo | Existing handoff tests still verify `stale_source`, 93,600 seconds versus 86,400 allowed, one receipt and zero published results. |
| Worker archive | All 19 archive entries matched current source. A fresh offline base-dependency environment imported and exercised the DSR capability and ACR private-client paths with trusted services, fixture composition and FastAPI absent. |
| Release inputs | 73 local inputs recorded after checking the precise 14 added/changed code and test paths against the pre-task manifest. This records local reproducibility, not connected release approval. |

Reproduce the suite with `uv run --offline --frozen --extra trusted pytest -q`, the demos with the two commands in the [README](../README.md#exercise-authentication-and-the-private-worker-api), and the release snapshot with `uv run --offline --frozen --extra trusted python qualification/release.py`. The original build commands below can build and check a fresh worker archive. Original November 5 artifacts and hashes remain historical evidence.

The synthetic gateway credential exercises the requirement to authenticate the gateway hop separately from the caller. It selects no production Entra/APIM protocol. Physical process/network isolation, real token verification, source identity and target log destinations still require owner-selected bindings and TP01/TP02. No new connected proof or human handoff acceptance is claimed.

## Original implementation · November 5, 2026

## What ran

A new local Git checkout was initialized at the handoff location. The design workspace was outside Git, the proposed implementation directory was absent, and no team checkout was supplied. No remote was configured. All application traffic used in-process capabilities or ASGI TestClient. No server, operating-system service or cloud resource was started.

All four delegated roles used `gpt-6.1-sol` with high reasoning and fresh context. One engineer implemented the trusted boundary, one implemented the graphs/SDK/evaluation and one independently wrote acceptance and adversarial tests. A fourth engineer authored none of the changes and reviewed the integrated diff, handoff and test evidence.

The first named DSR test ran against the missing implementation and failed with `ModuleNotFoundError: eva_force.contracts.types`. The principal reran the test after wiring the file-backed runtime and observed one pass before authorizing ACR work. In the completed demonstration the saved DSR event sequence was accepted → claimed → read_dispatched → evidence_retained → calculated → published. Pricing ACR also recorded review_pending. The saved DSR result distinguishes October 2 at 10:00 UTC source time from noon UTC generation time.

## Original packaged build

The counts below belong to the original wheel verification. The subsequent Finance rehearsal passed 181 tests with 61 recorded inputs, and the [developer handoff rehearsal](handoff-rehearsal.md) passed 183 tests with 64 inputs. The independent November 10 review section above records the current checkout verification.

### Reproduction

Run from the implementation root in zsh. The fixture source, tests, dependency resolution and build backend version are pinned. The commands below use a temporary build area and locally cached packages. On a new workstation, first run the setup command in README to obtain the dependency set and build backend. `uv build --offline` requires the build backend to be available locally.

```sh
area=$(mktemp -d)
uv lock --check --offline
uv build --offline --wheel --out-dir "$area/dist"
UV_PROJECT_ENVIRONMENT="$area/trusted" uv sync --offline --frozen --no-install-project --extra trusted --group dev
uv pip install --offline --python "$area/trusted/bin/python" --no-deps "$area"/dist/*.whl
"$area/trusted/bin/ruff" format --check .
"$area/trusted/bin/ruff" check .
"$area/trusted/bin/mypy" --no-incremental
"$area/trusted/bin/pytest" -q
"$area/trusted/bin/python" -I qualification/demo.py dsr
"$area/trusted/bin/python" -I qualification/demo.py acr
"$area/trusted/bin/python" qualification/release.py
"$area/trusted/bin/python" qualification/worker_bundle.py "$area/worker.zip"
UV_PROJECT_ENVIRONMENT="$area/worker" uv sync --offline --frozen --no-dev --no-install-project
LANGSMITH_TRACING=false LANGCHAIN_TRACING_V2=false "$area/worker/bin/python" -I qualification/check_worker.py "$area/worker.zip"
shasum -a 256 uv.lock "$area"/dist/*.whl "$area/worker.zip"
git diff --check
```

The first test can be repeated separately with `uv run --frozen --extra trusted pytest -q tests/test_dsr_fixture.py::test_dsr_returns_committed_fixture_result`.

|Check|Observed result|
|---|---|
|Platform and lock|macOS arm64, CPython 3.12.13, uv 0.11.16, SQLite 3.50.4. Universal lock resolved 56 packages including the local project. Final executions were on macOS.|
|Installed artifact|Built a wheel and installed it into a fresh environment. All 33 source and package-resource files matched the wheel byte for byte, including migrations and fixture profile.|
|Formatter / linter / type checker|56 Python files formatted, Ruff clean, strict mypy clean across 33 implementation and qualification modules.|
|Full installed suite|150 passed in 7.48 s. The 22 warnings came from the pinned LangSmith SDK's beta evaluation option and deprecated AST API.|
|DSR / ACR demonstrations|USD 97.50, approval not_required, one fixture read. USD 12.00 for A, approval pending, one fixture read.|
|Guarded application tests|Zero observed Internet-socket, DNS, listener or child-process attempts under the Python guard. The two demo commands separately verified packaged entry points.|
|Worker-only environment|A fresh base-dependency environment ran the worker ZIP in Python isolated mode. FastAPI, trusted backend and fixture composition were absent; DSR requested the three expected capabilities.|
|Release snapshot|59 code, fixture, migration, test, qualification and build inputs matched the recorded SHA-256 manifest. This is a local reproducibility record.|
|Package advisory check|On November 5, 2026, PyPI's version-specific JSON metadata listed no advisories for the 55 public locked releases checked. A target registry, image and platform scan remain release-owner work.|

## Review and corrections

|Reproduced finding|Correction and verification|
|---|---|
|P1. Restoring a revoked app or quarantined release revived an old worker.|Revocation now fences affected runs and invalidates served packets transactionally. Regressions cover revocation after read and after calculation, restoration, old-worker denial, fresh positive control and current reviewer fetch.|
|P2. A malformed successful public response retained a sensitive ValidationError through its exception context.|The SDK raises its bounded error after leaving the validation handler. Malformed responses, invalid identifiers and transport failures have dedicated canaries. The worker boundary also removes private exception chains and maps store unavailability to a safe code.|
|P2. Near midnight a watermark's offset date could cross the configured business-day cutoff.|Trusted rules convert the source timestamp to the release's business timezone before comparing the reporting date. Both offset directions have regression tests. Decimal addition also uses explicit precision independent of its caller's context.|

The reviewer independently reran 24 targeted regressions and verified one read, calculation event, publication event and result after repeated capability calls. The final review reported the three original findings resolved. Integration testing also caught concurrent duplicate reads invalidating the original dispatch, schema warnings reflecting untrusted input, and the evaluator's automatic Git metadata discovery. All have regression coverage. The principal reran the full suite against the final packaged code.

## Framework and evidence limits

The locked LangGraph 1.2.20 / LangChain Core 1.7.6 code uses StateGraph, typed input/output channels, Runtime.context and StructuredTool. Installed signatures confirmed the supported context, input/output, retry and strict tool-schema arguments. The fixed effecting nodes have one graph attempt; the trusted ledger owns retry and publication semantics. The graphs run without a saver. The native interrupt/serde probes are separate. Exact packet decisions run through the trusted API; LangChain agent-loop middleware is unnecessary for these fixed workflows. [Graph API](https://docs.langchain.com/oss/python/langgraph/graph-api) · [StateGraph reference](https://reference.langchain.com/python/langgraph/graph/state/StateGraph) · [StructuredTool reference](https://reference.langchain.com/python/langchain-core/tools/structured/StructuredTool) · [Persistence](https://docs.langchain.com/oss/python/langgraph/persistence) · [Interrupts](https://docs.langchain.com/oss/python/langgraph/interrupts)

LangSmith 0.14.17 with native scripted chat scored the ten local narration cases against predetermined outcomes. The explicit target-error control scored zero. The offline harness disables tracing inside the target, uploads and environment discovery. One version-specific Git metadata stub and the IPv6 import-probe handling are documented in the [evaluator notes](evaluators/README.md). The evaluator exercises synthetic responses. It produces no hosted experiment or independent measurement of model quality.

The fixture keeps source evidence inline in SQLite. Blob orphan reconciliation, provider-side execution lookup, gateway/token enforcement, actual network isolation, platform log destinations, regional latency and cloud costs require selected bindings. A dispatched call with unverifiable outcome retains its reservation and withholds publication. The human decision closes the fixture review; qualified durable graph continuation requires a separate TP03 if requested. See the [evidence gates](gates.md) and [work packages](work-packages.md).

## Retained build identities

|Local file|SHA-256|
|---|---|
|`uv.lock`|`7598c8e9fa435f5de6bcc4c68c603f87478dad4ac31432f1831ffc94a532d5e7`|
|`dist/eva_force_backend_fixture-0.1.0-py3-none-any.whl`|`59f7182380ab3ead04bcdc1e5008c36cb76ff23d1fa285d884a72588e001c7f2`|
|`dist/eva-force-worker-fixture-0.1.0.zip`|`9eab931476c258cc98fd4c291aad4aa776cb5a75f2792f228720f482c732d741`|
