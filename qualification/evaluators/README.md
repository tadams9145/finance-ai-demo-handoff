# Local synthetic evaluation

`offline.py` is qualification tooling, excluded from the worker package. It uses
the native `GenericFakeChatModel` and LangSmith `Client.evaluate` over local
`Example` objects. A caller runs the actual fixture graph and supplies a freshly
authorized `RunView`; the evaluator applies the same trusted narration checker
used by public views. Models receive run-scoped template/fact/event IDs only.
Financial values are rendered solely by the trusted deterministic template.

The separate intake probe uses synthetic excerpts with benign and injection-style mentions of B. It validates a scripted candidate against exact source spans. Only a separately submitted user selection can initiate an agreement read. The public fixture profile rejects document locators.

The narration reference cases cover confirmed typed intake, a fabricated approval, wrong-run refs,
malformed output, optional refusal/filter/timeout, required evidence failure,
inquiry and missing-selection clarification. Every local attempt counts as one
fake-model call. There is no provider model adapter; real model call count is
zero. Pytest independently observes native fake generation calls and denies all
network, DNS and process attempts, including caught attempts. A separate target
exception case scores zero and exercises the same denial boundary.

## Pinned local compatibility scope

For **LangSmith 0.14.17**, `upload_results=False` still initiates Git metadata
discovery in `langsmith.evaluation._runner._ExperimentManagerMixin` through
`ls_env.get_git_info`. Its `exec_git` shells out and catches even a denied process
attempt. The local harness therefore scopes a metadata-only stub returning `{}`
around `Client.evaluate`, explicitly supplies the synthetic `revision_id`, and
sets `omit_traced_runtime_info=True`. This stub is inside the actual local
success/error harness. It restores the original function on exit and never
patches an online application. Concurrency is zero; this tooling must not run
concurrently with a connected LangSmith process in the same interpreter.

Both target and evaluator open their own `tracing_context(enabled=False)` scope.
The runner also disables evaluator tracing, result uploads and client batching.
The synthetic client endpoint is unused; socket/DNS/process guards must remain
enabled. Removing the stub or changing the pinned SDK requires requalification.
The native runner reports its upload flag as beta; passing fixture scores do not
qualify cloud exports, model quality, host isolation or Finance acceptance.

The test composition sets `socket.has_ipv6=False` before third-party imports to
skip urllib3's local IPv6 availability probe. The guard still denies all INET
socket construction, DNS, connects, binds, sends and subprocess execution.

## Isolated interrupt probe

`tests/recovery/test_interrupt_roundtrip.py` uses native in-memory checkpointing
only. It covers sync/async pause/resume with fresh context, encoded channel data,
parent checkpoints, pending interrupt writes, thread separation and restricted
serde with pickle disabled. Native serde returns a primitive map for an unlisted
class while refusing reconstruction. A future trusted checkpoint ingress still
needs an exact bounded wire validator. This probe supplies no production saver,
authority, durability, cross-process recovery or exact-packet review guarantee.
