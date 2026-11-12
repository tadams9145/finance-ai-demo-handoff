# Review a synthetic quote

This starter reads a synthetic quote, waits for a separate reviewer, and saves
the exact reviewed recommendation after approval. The bundle includes an
available quote (`REQ-001`) and a stale source (`REQ-STALE`).

## Validate and rehearse

Install the matching EVA Workflow SDK Python wheel in a Python 3.12 environment. Use
the matching `eva-workflow-dev` wheel and its offline dependencies for local
rehearsal and Studio. Run these commands from the starter directory.

```sh
eva-workflow doctor
eva-workflow validate workflow.bundle.json
eva-workflow test
```

The bundle cases verify that the fresh quote waits for review and the stale
source blocks before review. The companion `review-cases.json` suite uses
separate author and reviewer sessions to test approval, rejection, stale
evidence after approval, restart after a committed decision, and a lost
decision response with replay. All cases use disposable databases and synthetic
fixtures. Use `--review-cases` to select a companion suite for another bundle.
Successful approval, restart, and replay cases verify that the result receipt
contains the reviewed fields. Rejection and stale-evidence cases verify that no
result was saved.

Run the additional fault and branch fixtures explicitly:

```sh
eva-workflow test workflow.bundle.json --review-cases fault-cases.json
eva-workflow test branch-workflow.bundle.json
```

The submission-fault report shows `application_outcome` and
`admitted_before_replay`. A timeout can leave the application uncertain even
when the test fixture knows exactly where the interruption occurred. Explicit
replay reuses the same intent and verifies that only one run was admitted.

## Try the workflow in Studio

```sh
eva-workflow dev --port 8788
```

Open <http://127.0.0.1:8788>. Open **Review a quote**, approve its synthetic
fixture contract, and publish the workflow. Copy its release ID from **API & SDK → SDK examples**
for the consumer commands. A reviewer uses the synthetic reviewer access code
printed by the current process to sign in and decide a waiting review in
Studio. Stop the foreground server with Ctrl-C to remove its temporary
workspace. Pass `--database NEW_PATH` to keep a new database. Pass
`--ui-directory PATH` to serve a separate compatible UI build.

## Submit or inspect from an application

The Python consumer uses the SDK's explicit loopback transport.

```sh
python consumer.py http://127.0.0.1:8788 submit RELEASE_ID quote-python-001
python consumer.py http://127.0.0.1:8788 inspect RUN_ID
```

For TypeScript, install the supplied client tarball in this directory and use
Node 24.

```sh
npm install --offline --ignore-scripts --no-audit --no-fund /path/to/eva-workflow-client-VERSION.tgz
node consumer.mts http://127.0.0.1:8788 submit RELEASE_ID quote-node-001
node consumer.mts http://127.0.0.1:8788 inspect RUN_ID
```

Replace `RELEASE_ID` and `RUN_ID` with Studio IDs. Save the request key with the
release and inputs before submitting. If the acknowledgement is lost, replay
with the same release, inputs, and request key. Each example prints the run ID
and status. Use Studio to review the packet, then inspect the same run ID.
