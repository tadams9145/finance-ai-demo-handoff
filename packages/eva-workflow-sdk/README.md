# EVA Workflow SDK 0.4.1

Synthetic, offline developer preview. Typed workflow and connector contracts,
portable bundles, validation, compatibility checks and an injected-transport client.
No model, database, cloud account, telemetry or credentials are discovered.

The package runs on Python 3.12 and depends only on Pydantic. It does not import
LangGraph, FastAPI, a database driver or a provider SDK. Execution uses a separate
Studio runtime through an explicitly supplied transport.

```python
from eva_workflow_sdk import Binding, FieldSpec, ValueSchema, WorkflowBundle

profile = FieldSpec(name="profile", type="object", properties=[
    FieldSpec(name="region", enum=["north", "south"]),
    FieldSpec(name="credit_limit", format="decimal"),
    FieldSpec(name="tags", type="array", items=ValueSchema(), max_items=3),
])
region = Binding(source="lookup", field="profile", path=["region"])
bundle = WorkflowBundle.load(open("workflow.bundle.json", "rb").read())
```

`WorkflowBundle.build(workflow, operations, tests)` validates a complete typed
workflow and pins its included synthetic operation definitions with a content hash.
`ConnectorPack` atomically registers data-only operation fixtures; each new operation
remains a draft until explicitly approved in the synthetic workspace. Changed
operation versions need new IDs. Bundle hashes are not publisher signatures.

```python
from eva_workflow_sdk import Client

client = Client(transport)  # caller supplies cookies, timeout and lifecycle
draft = client.import_bundle(bundle)
# A demo operator must approve the new fixture operations before publication.
release = client.publish(bundle.content.workflow.id, draft["revision"])
accepted = client.submit_run(release["id"], bundle.content.workflow.example_input,
                       key="application-request-001")
run = client.wait_for_run(accepted.id, timeout=30)
if run.result:
    evidence = client.get_evidence(run.id, run.result.receipt_id)
```

No implicit retries or redirects are enabled. On uncertain completion retain
`StudioRequestError.request_key`; check history before explicitly replaying the same
release, inputs and key. Diagnostic errors do not forward transport exception text.

The installed `eva-workflow --help` lists standalone `validate`, `pack` and `compare`
commands. Validation does not execute a workflow. Run fixture suites with the
separate Studio developer runner. Python is the local validation authority; the
TypeScript client and visual editor use the same API validation and execution.

This is an experimental 0.4.1 release, qualified only on the stated interpreter.
Pin the version. Schema v1 remains supported; nested schemas require v2. Future
breaking changes require release notes and migration guidance. Production identity,
live adapters and distributed execution remain deferred. Schema v3 supports one
independent review before saving an exact approved result. Durable execution requires
the matching 0.4 Studio foreground worker and a retained local database.
`StudioWaitTimeout.run_id` preserves the accepted run when polling times out; it does
not cancel or resubmit. Legacy `run`/`start_run` remain synchronous.
See the experiment's `SDK_HANDOFF.md` for complete demos, limits and verification.

Milestone 2B adds typed review packets and decisions: Python `reviews`, `get_review`,
`decide_review`; TypeScript `reviews`, `getReview`, `decideReview`. Waiting returns
on `awaiting_review` and `rejected` as well as completed/blocked. Supply a reason,
exact packet digest and explicit idempotency key. A lost response never causes an
automatic retry; replay the identical request and key or inspect the decision.

`sign_in_fixture` / `signInFixture` use only an opt-in host-generated synthetic
identity code. They do not implement enterprise authentication. Authors cannot
approve their own proposals; reviewer grants are checked again during continuation.
Upgrade strict 0.3 clients before enabling review workflows. Existing v1/v2
bundles and prior runs remain readable by 0.4. See `MILESTONE2B_HANDOFF.md` for
full restart, receipt-tracing and blocked-run examples without database access.


The 0.4.1 patch validates and snapshots mutable decision requests before sending.
Responses and ambiguous failures remain bound to that dispatched action and key.
Completed review runs must carry both an approved decision and approved result.
Python recomputes packet and receipt hashes; these consistency checks are not
approval signatures. The patch adds no wire schema or database migration.
See `PILOT_SDK_REVIEW.md` for the independent regression evidence.
