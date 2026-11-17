# Production architecture evaluation

17 November 2026. Design evaluation only, grounded in the current repository and its offline contracts. No production service, provider, account or cloud resource was configured. This is not a deployment approval or a vendor capability assessment.

## Decision

Retain the versioned workflow contract and deterministic evaluation boundary. Keep Studio authoring, execution, independent review and business-system writes as distinct responsibilities. A production runtime must preserve their existing authorization, evidence and recovery invariants. The current single-process SQLite fixture server is a reference implementation, not a qualified distributed service.

| Boundary | Proposed production design | Evidence required before adoption |
| --- | --- | --- |
| Hosting | Separate authoring/API service from execution workers; keep immutable release artifacts in durable storage. Choose platform only after Ecolab supplies hosting and data-location requirements. | Restore rehearsal, availability objectives, resource limits, release rollback and dependency inventory. |
| Identity | Replace fixture access codes with approved enterprise identity. Resolve current team, division, review level and operation permissions on the server. Preserve independent reviewer and required reasons. | Tenant-isolation tests, revoked-role tests, session expiry and identity-provider approval. |
| Persistence | Transactional run/review/intent storage, immutable evidence, fenced execution leases and a transactional event outbox. Evaluate migration from SQLite separately. | Crash windows, concurrent claims, stale worker denial, backup recovery and migration parity. |
| Workers | Bounded task execution and explicit retry. Distinguish pure recomputation from uncertain external writes. A worker's lost acknowledgement must preserve the original intent key. | Multiple-worker fault injection; no duplicate accepted transition or silent write replay. |
| Connectors | Typed operations with explicit authorization, effect classification, bounded timeouts and reconciliation contracts. Keep credentials out of definitions, generated projects, receipts and diagnostics. | Approved sandbox credentials, provider-specific idempotency/reconciliation behavior, least-privilege review and redaction tests. |
| Events | Durable scoped ordering, authenticated cursors, explicit retention expiry and snapshot reconciliation. Consumers deduplicate by stable identity. | Reconnect, duplicate, reordered delivery, cursor expiry, revocation and outbox recovery. Do not promise exactly-once downstream effects. |
| Extensions | Retain the narrow arithmetic-only Wasm profile until a separate threat model and isolation evaluation justify a broader language/runtime. No arbitrary Python or JavaScript in the privileged API process. | Resource exhaustion, denied host access, termination, dependency integrity and sandbox escape evaluation. |
| Model assistance | A separately approved provider may propose editable rule drafts. It cannot rewrite independent expectations, publish, approve or become runtime prompt-as-code. | Model/data policy, evaluation corpus, prompt/data isolation, cost limits and human adoption controls. |
| Observability | Keep operational traces separate from evidence receipts. Export is opt-in and approved; instrument failures cannot change business outcomes. | Secret-sentinel tests, exporter outage tests, access controls and retention approval. |
| Finance ownership | Springboard retains final SAP posting. Draft write-back stays unresolved and disconnected. DSR stays a separate workflow. | C01–C12 Finance decisions and approved integration contracts; simulated statuses are not proof of real integration. |

## Production admission sequence

1. Obtain product ownership, data classification, deployment constraints, availability and recovery objectives, and approved retention/deletion rules.
2. Complete browser/accessibility and unfamiliar-author qualification on the offline release. Record Finance-owner decisions independently.
3. Specify identity and storage interfaces; prove tenant isolation and durable recovery in a disposable environment.
4. Add distributed execution and event delivery under explicit failure tests, retaining exact release and intent identities.
5. Introduce one approved connector in a non-production sandbox. Prove unknown-outcome reconciliation before broader integration.
6. Complete threat modeling, operational ownership, rollback/restore rehearsal and explicit production authorization.

No provider, deployment size, throughput, cost or SLA is asserted here. Those require measured workload and organization-specific decisions. The next engineering artifact should be an approved architecture decision record for the chosen identity/storage/hosting boundary, not a speculative deployment.
