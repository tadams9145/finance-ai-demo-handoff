# Compare a fictional ACR machine-price calculation

This example checks whether a Studio-authored rule can reproduce a pricing calculation already defined by the synthetic Finance workflow. It uses the documented `demo-machine-v1` fixture for division DEMO, USD per each, with one machine-price change. The Finance workflow remains the authority for document reconciliation, freshness, reviewer eligibility, exact result publication and disposition claims. The comparison run produces its own separate synthetic result and receipts.

| Source facts | Expected protected finding |
| --- | --- |
| No in-flight OPA, requested amount at least both PC1 and Preferred | `passes`, with both comparison flags true |
| No in-flight OPA, requested amount below either reference | `below_reference`, with an explicit return-for-changes proposal |
| In-flight OPA on a machine-price change | `opa_in_flight`, with no price comparison |
| Missing required source fact | Blocked assessment, no business disposition |

For an eligible comparison, the delta is requested minus current, rounded once to two decimal places using half-even. The workflow compares the amounts against the references before rounding the delta. A reviewer can approve a return-for-changes proposal. Rejecting the approval packet is a separate terminal outcome and produces no disposition. Superseding a dossier invalidates old eligibility, including when its external revision is unchanged.

Run the example only against its fresh temporary workspace. The in-process API transport and worker exercise the real authoring, publication, source registration, run and review paths without opening a listener. Frozen rule/workflow identities and comparison evidence are recorded alongside the separate Finance release and case generation.

## Owner decisions

The fictional price references, OPA handling and route labels come from the retained ACR contract. The Finance-owner C01–C12 decision register remains the source for real policy. This rehearsal supplies no owner sign-off, production credentials, document ingestion, live write-back, external posting or DSR adoption. SAP posting remains Springboard-owned. See [the Finance contract](../../docs/FINANCE_ACR_CONTRACT.md) and [the owner-dependency checkpoint](../../docs/FINANCE_ACR_PROGRESS.md).

## Reproduce

From the repository root, run the module against the prepared offline environment. Choose a new output filename. The runner creates and closes a disposable Studio database, uses separate author and reviewer fixture sessions, and writes only its evidence summary to the chosen path. It uses a fixed fixture clock to make source-age boundaries reproducible. It does not open or refresh a retained demo workspace.

```sh
comparison_dir=$(mktemp -d /tmp/eva-acr-comparison.XXXXXX)
.venv/bin/python -m examples.custom_logic.acr_comparison "$comparison_dir/report.json"
```

The report identifies the policy, exact rule and both workflow releases. A matching line is reported only after the protected Finance case, reviewed packet, cited source line and candidate run all pass their separate checks. Review rejection remains independently visible even when both calculations agree. See [the retained evidence](../../provenance/custom-logic/acr-fixture-comparison.json).

## Recorded results

Eight scenario records include five exact line matches. Approved continue, approved return, rejected return, OPA hold and a corrected source all matched the protected line evidence. The rejected packet produced no Finance result. The held OPA skipped price calculation. Stale and superseded cases were denied, and missing facts produced no review, candidate or claim. Correcting the missing fact changed the Studio generation at the same external revision and required a new independent review.

The evidence file was produced with physically installed Python SDK and developer runtime 0.10.0 wheels from `build/custom-logic-final-r3/packages`, copied example sources, separate fixture identities and a fresh database outside the checkout. Its SHA-256 is `a1dafb7a31bbf93c0ba0a83e07964ebbc3b692d4bc72e7801ee08994a64ecd43`. Source commit `ddd874a` retains the comparison runner and tests.

| Stable identity | SHA-256 |
| --- | --- |
| Fictional Studio definition v1 | `bb3a3c0cdbed8b1000c842095a0660578b68e7f2fcb203fb06fbfab151c22942` |
| Separate generic workflow material | `d44fa3a4985bdcd107d0cc6e372755a346656f872c17758dd37d000a488151d7` |
| Unchanged protected Finance release material | `42ee3f2af2d104284510806059e4cd4a747595c9d9da73c607f138c033ce1037` |

The combined run passed 132 tests, including seven new rule/comparison tests and 125 existing Finance/Desk regressions. Strict mypy passed on both example modules. Ruff and format checks passed on the four new Python files. An independent Astra High reviewer exercised 64 numeric/OPA vectors, reran the seven focused tests and all eight scenarios against separate extracted final wheels, and checked the retained evidence checksum. All deterministic observations matched. Independently allocated run and release IDs and the hashes that cover those IDs vary between fresh workspaces.
