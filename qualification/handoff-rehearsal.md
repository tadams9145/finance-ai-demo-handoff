# Developer handoff rehearsal · November 5, 2026

**Independent API-only repeat, November 10:** a fresh Sol 6.1 reader followed only README/onboarding before source review. It reproduced DSR, ACR and stale-source `--inspect` demos, traced DSR's result to its receipt and source invocation, and diagnosed withheld publication without opening any database. Each demo made one source read. Its later source review found SDK response-binding, timestamp-consistency and retained-input authorization gaps; those were fixed and independently rechecked. See the current [verification record](verification.md). The timestamp consistency limitation is explicit in the guide. Human acceptance remains open.

**November 10 update:** the [current guide](onboarding.md) traces evidence and diagnoses blocked runs through authenticated SDK calls using `--inspect`. SQL inspection remains optional. Automated tests cover DSR, ACR and stale-source inspection, including one read per run and retained lineage. The fresh-reader observations below describe the earlier SQL-based guide; they are not a new independent or human acceptance of the API revision. Current test and package evidence is in [verification](verification.md#evidence-api-sdk-and-run-history--november-10-2026).

The first fresh Sol 6.1 reader ran the demos using the written handoff. DSR returned USD 97.50 after one read. ACR returned USD 12.00 for A after one read, with pricing review pending. The Finance command also printed a run, receipt and fixture execution ID. Its intentional comparison mismatch returned HOLD after the underlying result had already been published.

The reader could not independently inspect that receipt after the demonstration discarded the database. The original guide described recovery, but gave no command to reproduce a run with a blocked lifecycle. It also left the original 150-test, 59-input build counts easy to mistake for the later 181-test, 61-input checkout.

The revised [walk-through](onboarding.md) provides an opt-in retained database, two read-only queries, a deterministic stale-source case and cleanup. The [original packaged-build evidence](verification.md#original-packaged-build) is dated separately. Only qualification tooling and handoff materials changed.

## Independent repeat from the revised guide

A second fresh GPT-6.1 Sol agent on high reasoning used only the README and developer walk-through. Both demo commands and both separate SQLite inspections exited 0.

|Observed item|Evidence from the reader|
|---|---|
|Completed DSR|The API and independent SQLite query agreed on USD 97.50, run `3c4d1123-dfb4-499e-a4a4-688115f2f5ab` and receipt `0beb10f1-641d-447f-ad4b-d41a9741d7a0`.|
|Source execution|The receipt identified fixture execution `202c995dda7940509bc06bcfaf56838f`, operation `dsr.read.v1` and identity `fixture-reader`. The ledger recorded a successful invocation. Source business time was October 2 at 10:00 UTC, and the receipt was captured at noon UTC.|
|ACR control|Run `86fe5f4d-a55d-4496-bdc6-bb7abc84c127` returned USD 12.00 for agreement A after one read. Pricing review was pending.|
|Blocked DSR|API and ledger agreed on run `0afa7b0e-80df-4106-80af-f799aad3fc31` and receipt `d0ede803-c337-41d4-a8c7-2d0e2e6efef3`. The lifecycle was `blocked`, the outcome was `insufficient_evidence`, and the reason was `stale_source`. The public result was null.|
|Diagnosis|The October 2, 10:00 UTC watermark was 93,600 seconds old at October 3, noon UTC. The worker read once, retained one receipt and published zero results. The reader confirmed cleanup of both ledgers and their temporary directory.|

The first blocked-case inspection verified the source age directly and took the allowed age from the guide. The final walkthrough also prints the fixture profile's numerical limit and digest so the reader can compare it with the release bound to the run. On a fresh repeat, the reader matched the independently loaded fixture profile digest to the stored digest `4719f9fb3d1476ffe81c10ca1529397e95743bd33a7d114f97d678411cff8601` on blocked run `456baa11-6389-40df-a61e-53cdf197bd57`, receipt `55dab37f-0ec4-42dc-8f39-a479ff97192d`. The measured 93,600 seconds exceeded that profile’s 86,400-second limit by 7,200 seconds. The reader verified cleanup again. This exercise used synthetic data and AI readers. Human maintainer sign-off and connected proofs remain open.

## Principal verification

The full offline checkout suite passed 183 tests in 8.26 seconds with the 22 previously recorded LangSmith dependency warnings. The two added regressions run the handoff cases through the API, inspect the saved ledger with the same SQL files the reader uses, and check that reusing a file path preserves its earlier run. A separate CLI check confirmed exit 2 and an identical database SHA-256 after attempted reuse. Ruff format and lint, strict mypy, and all 64 local release input hashes passed.

```sh
uv run --offline --frozen --extra trusted pytest -q
uv run --offline --frozen --extra trusted ruff format --check .
uv run --offline --frozen --extra trusted ruff check .
uv run --offline --frozen --extra trusted mypy
uv run --offline --frozen --extra trusted python qualification/release.py
```
