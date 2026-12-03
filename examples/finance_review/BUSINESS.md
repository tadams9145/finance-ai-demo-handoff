# Fictional ACR business assessment

`finance-acr-business-v1` uses the fictional `demo-machine-v1` policy. Division, prices,
roles, OPA behavior and routing labels are demonstration configuration. Finance owner decisions
C03, C04, C05, C06, C08, C10, C11 and C12 remain open.

Import and publish [workflow.business.bundle.json](workflow.business.bundle.json) in a disposable
Studio workspace. The legacy `finance-acr-review` workflow and its consumer contracts remain
separate. The published business release pins the two versioned operations, executable graph,
evaluator ID and source digest, and policy digest. Studio executes its installed evaluator for
those operations. The data-only bundle carries the graph, schemas and sample scenarios.

## Source snapshot

Register an ACR dossier as a case before submitting its generation and exact dossier to the
workflow. `example_dossier(now_iso)` creates a starting dossier using an injected UTC clock.
With no argument it returns the reproducible sample used in the bundle. A source watermark can
be at most 1,800 seconds old, including the cutoff, and the snapshot must have complete coverage.
Studio measures source age against its own clock at protected transitions. The review packet has
a separate expiration time.

| Dossier fields | Shape and limits |
| --- | --- |
| `acr_id`, `revision`, `agreement_id` | IDs use `ACR-` and `AGR-` with 1–24 digits. Revision is a positive integer. |
| `division`, `policy_id`, `opa_status` | `DEMO`, `demo-machine-v1`, and `none` or `in_flight`. |
| `source_as_of`, `effective_on` | UTC date-time ending with `Z` or `+00:00` and an ISO calendar date. |
| `documents` | 1–4 `{id, text}` objects, with at most 2,000 characters per document. |
| `changes` | 1–8 `{id, kind, current, requested, pc1, preferred, currency, unit, document_id}` objects. |
| `coverage_complete` | Boolean. `false` blocks the assessment. |

Each document starts with one `ACR` record and then contains one or more `CHANGE` records. Use
ASCII and LF line breaks. A single final LF is allowed. Document and change IDs use 1–64 ASCII
letters, digits, underscores or hyphens and start with a letter or digit. Every change has
exactly one matching document record. Metadata and values must agree character for character,
including decimal scale and timestamp spelling.

```text
ACR|acr_id|revision|agreement_id|division|source_as_of|effective_on|opa_status
CHANGE|id|kind|current|requested|pc1|preferred|currency|unit
```

```text
ACR|ACR-5101|1|AGR-8101|DEMO|2026-11-16T12:00:00Z|2026-11-16|none
CHANGE|LINE-1|machine_price|100.00|120.00|110.00|115.00|USD|each
```

Use decimal strings with 1–6 fractional digits. A structured `null` corresponds to `MISSING`
in the document. Missing values, duplicated records, disagreements and unsupported document
formats stop the assessment with a bounded error code. An explicit `0.00` is a quoted value.
Prices and reference values use `USD` per `each`.

## Findings and route drafts

| OPA status | Change kind | Fictional rule |
| --- | --- | --- |
| `none` | `machine_price`, `simple_add` | Apply the price comparison. |
| `in_flight` | `machine_price` | Propose return and identify the line requiring OPA resolution. |
| `in_flight` | `simple_add` | Apply the price comparison. |

The price rule compares the requested decimal with PC1 and Preferred at full precision. Both
comparisons must pass. The displayed delta is requested minus current, rounded half-even to
two decimal places. A case with any failed or OPA-held line proposes `return`. Every line
retains an outcome and a citation with document ID, SHA-256 digest of the exact document text,
and one-based line number. Compared lines also retain the four source values, currency, unit,
both comparison results and the delta.

| Example values or branch | Expected finding | Expected proposal |
| --- | --- | --- |
| Current `100.00`, requested `120.00`, PC1 `110.00`, Preferred `115.00` | Both pass, delta `20.00` | `continue`, route to `DEMO-ZCAF-1` and `Demo COE approver` |
| Same values with requested `105.00` | Both fail, delta `5.00` | `return`, send corrections to `Demo sales admin` |
| In-flight OPA with a machine price change | OPA hold, comparison omitted | `return`, resolve OPA and submit a fresh snapshot |
| In-flight OPA with a simple add using base prices | Both pass, delta `20.00` | `continue`, route to `DEMO-ZCAF-1` and `Demo COE approver` |

The graph uses a native condition to run the in-flight OPA validation step when applicable.
Both paths reach the cited assessment, then one independent review. Approval publishes the
exact reviewed fields, including the route or return draft and a specialist note. A review
rejection ends the run without a disposition. Submitting corrected source facts creates new
review eligibility and preserves earlier review history. The approved proposal can be consumed
as a local synthetic handoff.

## Regenerate and check

```sh
.venv/bin/python -m examples.finance_review.business /tmp/workflow.business.bundle.json
diff examples/finance_review/workflow.business.bundle.json /tmp/workflow.business.bundle.json
.venv/bin/python -m pytest tests/test_finance_business_domain.py -q
```
