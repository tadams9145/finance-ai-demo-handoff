# SDK 0.5 developer experience

Implement the eight authorized improvements: starter CLI; explicit transports and
async Python; safe structured errors; Python/TypeScript API parity; workflow-specific
types; tested Studio examples; reusable synthetic review tests; bounded run watching
and evidence tracing. Include workflow comparisons and migration documentation.

The core SDK stays lightweight. The optional eva-workflow-dev package contains the
foreground runtime and Studio UI. Use only synthetic in-memory or loopback operations.
Do not add external providers, telemetry, ambient credentials, automatic mutation
retries or persistent background services.

Unknown outcomes retain the exact dispatched request and key. Stopping observation
does not cancel or resubmit work. Preserve independent human review and exact result
matching. Preserve existing artifacts, databases, the reference fixture and user services.

GPT-6.1 Sol agents own Python, TypeScript, CLI/testkit, codegen/diff and Studio changes.
Root owns integration, exports, versioning, packaging, documentation and manifests.
After integration, GPT-6 Astra reviews at high effort. Fix confirmed defects and
recheck them. Distinguish executed verification from environment-blocked browser work.
