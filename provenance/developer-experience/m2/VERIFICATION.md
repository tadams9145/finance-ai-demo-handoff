# M2 verification

Implementation: SDK/runtime 0.7.0 adds directional release-contract comparison,
exact consumer lock checks, explicit CI exit codes, controlled simulation,
read-only doctor checks and locally bundled searchable API documentation.

Integrated Python suite: 342 passed. TypeScript: 43 passed. Strict mypy: 42
source files. Ruff and UI typecheck/build passed. Comparison parity covers
17 release pairs and nine lock cases with no disagreement. Documentation
regeneration/drift and actual-schema search checks passed. Each endpoint has
a success schema; the audit explicitly identifies workflow-dependent fields
and examples that require release-specific validation.

The prior installed-consumer offline rehearsal passes core isolation, generated
Python/TypeScript types and all five original review scenarios with packaged
runtime. Listener-dependent snippet and HTTP tests are explicitly skipped,
not reported as passes. See legacy-installed-offline.txt.

M2 native Chrome loaded the actual-component/mock-API harness at1024pixels with
zero document overflow. Further native actions stopped when the active Chrome
window changed during control. Documentation loading/retry/search keyboard,
responsive axe and visual pixels remain unverified. M1 targeted native results
remain scoped to M1. Full automated/live browser and human usability criteria
remain incomplete for the environment reasons documented in M1.

Final archives, source/build hashes and documentation audit are in packages-final
and ui-final/api-docs. Expanded installed-consumer evidence is recorded separately
when its gate completes; do not infer HTTP transport qualification from ASGI.

Expanded installed gate passed in installed-final-r2.txt: fourteen worker CLI
scenarios per language, ten admitted runs and one demonstrated effect each;
two branch projects per language, matching CI exit codes 0/2/3/1, and five
controlled fault exercises. Exact exported CLI entrypoints used injected ASGI
transports; no HTTP listener. Initial candidate-fixture failure was fixed by
validating/normalizing new fields before computing their release digest. No
acceptance assertion was relaxed.
