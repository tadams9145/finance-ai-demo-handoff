# Independent Studio review

## Handoff rehearsal before source inspection

I started with `START_STUDIO.md` and the documents it names. The offline launch command worked on port 8788 with a temporary database. I used an isolated Chrome session with requests restricted to that loopback origin. The documented browser command only names port 8787, which was already in use, so I followed the UI steps directly. I used no database access during this rehearsal.

I inspected the service case request and response contracts, ran the urgent case, and followed **Input provenance → summary → Trace receipt**, then **Input provenance → description → Trace receipt**. Three API evidence responses confirmed the saved result → `model.summary.v1` → `case.lookup.v1` chain. Each receipt carried an invocation ID, a release digest, and a content digest. The result showed **Review pending** and identified the summary as an **AI draft**. The routine case completed without the scripted AI step. The stale case stopped at **Read service case** with `stale_source`, an age of 26 hours against the 24-hour limit, no receipts, and no saved result. The receipt IDs and run evidence are in `provenance/independent-handoff.txt`.

The documented offline SDK rehearsal also completed. It verified the two branches, the blocked case, receipt lineage and request replay with zero guarded network or process attempts. The browser steps require expanding Input provenance again after each receipt transition. The handoff would benefit from a copy-ready browser command that accepts a different loopback port.

## Findings and changes

| Finding | Change and verification |
|---|---|
| A graph failure after the result transaction could overwrite a completed run with a blocked status while leaving its result visible. | Terminal states now remain terminal. The regression raises after graph execution and verifies that the completed run and its receipt remain readable. |
| Opening the same database in a second Studio could mark an active run interrupted. | A Studio instance holds an advisory lock on the database's sibling `.lock` file. The lock uses a resolved path, and hard-linked database files are rejected. The test rejects a second owner and the existing restart test confirms recovery after the first owner closes. |
| An approved operation with a declared request field such as `site-id` could never be mapped. | Operation bindings now accept the exact declared field names. A separately authored workflow maps a dashed input and a dotted response field and completes. Result field names still follow the editor's simple identifier rule. |
| Run details could present a saved field origin that disagreed with its receipt. Malformed stored JSON returned a generic server error. | The server checks the saved result and origins against the committed publication receipt. Invalid stored JSON returns a bounded integrity response. Both cases have direct regressions. |
| SDK identifiers went into route paths unchecked. Some malformed response envelopes, boolean revisions and substituted identifiers passed through. The generated retry key disappeared after a lost response. | The SDK validates path identifiers, required response fields and relevant response IDs. `StudioRequestError` gives a bounded diagnostic and exposes the run request key. Tests inject failed transports and malformed or substituted responses, then verify an explicit replay produces the original run. |
| Browser JSON parsing collapsed duplicate keys. A run input edit could discard a valid retry key. The SDK snippet could publish an earlier saved revision while the API view displayed a dirty draft. | The editor forwards original JSON for server validation, retains the key for each submitted release and input text until a response arrives, and displays a save call for dirty drafts. Browser tests reject ambiguous run and operation JSON, recover the committed run after a lost response, and verify the exported definition and SDK snippet agree. |
| Local session updates could race, and a non-ASCII CSRF header raised a server error. | Session creation is synchronized and invalid CSRF input returns a bounded 403. |

I exercised the AI-draft boundary independently at authoring and execution. The API rejected a condition driven by scripted AI output. I then simulated an admission-validator failure in an isolated test. Execution blocked at the condition, retained the earlier synthetic source and draft receipts, and produced no result. The installed LangGraph release already supported step IDs matching state keys, and the existing JSON handling already rejected an unpaired Unicode surrogate before a write. Those two cases passed as controls.

## Verification

| Check | Result | Evidence |
|---|---|---|
| Studio suite | 87 passed under the IP, DNS and process guard, including 23 independent checks | `provenance/independent-studio-tests.txt` |
| Fail-first checks | Seven initial Python failures and five additional SDK envelope failures reproduced before the fixes. The old UI returned 201 for an ambiguous run input where the check expected 422. | `provenance/independent-fail-first.txt`, `independent-sdk-fail-first.txt`, `independent-browser-before/browser-report.json` |
| Browser and UI | Ten journeys passed on Chromium, with zero external page requests and page errors. Axe returned zero violations in four tested states. TypeScript, Vite, and the static UI audit passed. | `provenance/independent-browser/browser-report.json`, `independent-ui-build.txt`, `independent-ui-audit.json` |
| SDK and Python quality | Offline SDK rehearsal passed with zero guarded attempts. Mypy, Ruff, and format checks passed. The SDK also ran against the default loopback launch. | `provenance/independent-sdk-demo.json`, `independent-default-smoke.txt` |
| Preserved fixture | 489 original tests passed with 22 preexisting warnings. 94 release inputs matched. DSR returned USD 97.50, ACR returned USD 12.00 with review pending, and the original stale DSR case blocked with `stale_source`. | `provenance/independent-baseline-tests.txt`, `independent-release.txt`, `independent-dsr.txt`, `independent-acr.txt`, `independent-dsr-stale.txt` |
| Preservation | All 105 original files and all 105 copied baseline files matched the snapshot. Original Git status matched. | `provenance/independent-preservation.json` |
| Default build | Five served files matched the verified UI build. Four earlier hashed assets remained available for the open browser. | `provenance/independent-build-sha256.json`, `independent-default-smoke.txt` |

The temporary review server on port 8788 was stopped after verification. The existing 8787 session retained its process and temporary database. Its loaded Python code is from before this review. The default static directory now serves the verified UI on a fresh page load, and a newly started server uses the updated Python code. Use a fresh temporary server if the older workspace must stay open.

These results apply to the synthetic workstation experiment. The SDK checks response shape and identity at the transport boundary. SQLite digests detect accidental inconsistency under the local storage assumptions, and the database lock coordinates Studio processes using the same local file. Production identity, authorization, integration, recovery, independent cryptographic evidence, and Finance acceptance remain outside this review.
