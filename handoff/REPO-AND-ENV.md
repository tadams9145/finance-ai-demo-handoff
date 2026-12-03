# Repository and environment

Line numbers were taken at the starting commit, or after the security commits where marked. On `main` they may have shifted by a few lines. They came from reading, not running; confirm each when you open the file.

## 1. Confirm the starting point

```sh
git branch --show-current                                   # expect main
git status                                                  # expect clean
git merge-base --is-ancestor 7cf631aa7acfe6b4600a54fbab0cc9c9308177a7 HEAD && echo ok   # expect ok
git log --oneline 7cf631a..HEAD                             # expect seven "security:" commits and one that adds the handoff documents
```

If any of these differs, stop and ask.

`7cf631a` is the starting commit: the last one with a recorded clean test run. The seven security commits on top of it are described in section 4.

## 2. Layout

| Path | What it is |
|---|---|
| `packages/eva-workflow-sdk/` | Python SDK `eva_workflow_sdk` 0.10.0: client, command line `eva-workflow`, contracts, validation, code generator, integration templates |
| `packages/eva-workflow-dev/` | Packaging for `studio_lab` |
| `packages/eva-workflow-client/` | TypeScript client, with a checked-in `dist/` |
| `studio_lab/` | Studio API and runtime: `api.py` (FastAPI), `runtime.py`, `graph.py`, `reviews.py`, `finance*.py`, `server.py` |
| `studio-ui/` | React 19, Vite 7, React Flow 12, Tailwind 4 |
| `studio_tests/`, `tests/` | pytest suites |
| `examples/finance_review/` | The pricing-review example the demo builds on |
| `examples/m1-authoring/`, `qualification/m1/`, `studio_lab/m1_fixtures/` | The nine-step compiled review and its scorer. Out of scope; do not change |
| `scripts/` | Builds and demo scripts |

Toolchain: Python 3.12.13 (`.python-version`), uv 0.11.16, lock file `uv.lock`. Node 22 or later, lock file `studio-ui/package-lock.json`.

## 3. Set up and run the test gate

```sh
export UV_PYTHON_DOWNLOADS=never UV_LINK_MODE=copy LANGSMITH_TRACING=false
uv sync --frozen --extra trusted --group dev      # add --offline if the cache is warm
.venv/bin/python scripts/security/check_local_dependencies.py
.venv/bin/python -m pytest -q -rs
.venv/bin/python -m mypy
.venv/bin/ruff check --output-format json ; .venv/bin/ruff format --check
(cd studio-ui && npm ci --ignore-scripts --no-audit --no-fund && npm run build)
node --test studio-ui/tests/*.test.mjs
```

Expected at the starting commit (recorded on macOS; see `reference/BASELINE-TEST-RUN.md`):

- pytest: 1,249 passed, 2 skipped. Both skips are in `studio_tests/test_frontend_audit.py`.
- mypy: clean.
- Studio JavaScript tests: 15 of 15. TypeScript client tests: 65 of 65.
- ruff: 17 lint and 6 format failures already exist. The gate is "no new diagnostics", not "clean".

If your counts differ, stop and ask. Save the baseline numbers for the report. On an operating system other than macOS some checks may behave differently: the scorer under `qualification/m1/` needs a macOS-only tool, and it is out of scope, so do not run or repair it.

## 4. The security commits, already applied

Seven commits from an earlier security review sit on top of the starting commit. You do not need to apply them.

| Commit (original ID) | What it adds |
|---|---|
| `3841e11` | Unknown producers count as AI drafts (`origins.py`) |
| `3e36a66` | No default author session; explicit sign-in |
| `e6ea015` | Tool approval, publish and activate become separate; adds `studio_lab/governance.py` and `POST /api/releases/{id}/activate` |
| `e0bd76d` | Rechecks the submitter at each execution boundary |
| `caeea23` | Row integrity check with an external key (`EVA_STORE_MAC_KEY` or `EVA_STORE_MAC_KEY_FILE`) |
| `7776830` | Idempotency keys scoped to the caller |
| `3ef3624` | Review freshness tied to source versions |

Their IDs on `main` differ, because they were re-applied; each commit message names its original ID. Each one changed a log file, `docs/security/evidence/commands.jsonl`, that the starting commit does not have. That file was left out every time; nothing else conflicted.

**Two baselines.** Section 3 gives the numbers recorded at the starting commit. To check your machine against them, run section 3 at that commit and then come back:

```sh
git checkout --detach 7cf631aa7acfe6b4600a54fbab0cc9c9308177a7
# set up and run the gate as in section 3; expect the recorded numbers
git checkout main
```

At that commit the `handoff/` folder and `PRD.md` are not in the working tree; they return when you check out `main`. Then run the gate on `main` and record that as your **working baseline**. The pytest count is higher there, because the security tests are present, and some tests fail for the reasons in section 5. Every later "no new failures" is measured against the gate as it stands once work item 0 is finished.

## 5. What breaks after the security commits, and must be fixed first

These are expected. Fixing them is the first work item (`DONE-AND-REPORT.md`, item 0).

1. **The Studio will not start without the integrity key.** The key is set only for pytest (root `conftest.py`). `python -m studio_lab.server`, `eva-workflow dev`, `eva-workflow test`, `scripts/build_api_docs.py` and `scripts/build_sdk.py` all need it. For local work, keep one key file in `.demo-tmp/` at the repository root (add `.demo-tmp/` to `.gitignore` first) and pass its absolute path by `EVA_STORE_MAC_KEY_FILE`. The key is hex, at least 64 characters; the path must be absolute and not a symlink; set exactly one of the two variables. Make `eva-workflow test` and `eva-workflow dev` create a throwaway key for their throwaway store when none is set. Never commit a key. Use `.demo-tmp/` for every scratch folder this pack mentions, including the empty folders in steps 1 and 7.
2. **No one can approve a tool or activate a release locally.** Identities are seeded in `studio_lab/runtime.py:116-129` (on `main`); `studio_lab/server.py:251-254` creates access codes only for author, reviewer, observer and supervisor. Set up the demo identities in section 6.
3. **Nothing loads the pricing review into the Studio.** `--review-fixtures` loads only a review template, and the server has no flag to load a bundle. Later, once the demo workflow's parts exist (work item 2), add a `--demo` flag that seeds the demo identities, their Finance grants, and the three operations already approved by `release-owner` (look at `examples/finance_review/business.install()` for the existing way in). It does not install or activate the demo workflow: the analyst builds it in step 2. Until then use `--review-fixtures`.
4. **The UI still assumes an author session.** Default identity at `studio-ui/src/App.tsx:332-337`; "Approve fixture" at `:1942`; "Publish & run" at `:973` and `:1006` never activates. There is no activation screen.
5. **Demo scripts call the API with no sign-in:** `scripts/studio_demo.py:56`, `foundation_demo.py:30`, `recovery_demo.py:39`, `build_finance_desk.py:155`. Fix only the ones the demo uses.
6. **The TypeScript client's `dist/` is stale.** Regenerate it (section 8). The repository documents no single command for the 65 client tests. See how `reference/BASELINE-TEST-RUN.md` ran them; if you cannot reproduce 65 of 65 at the starting commit, say so in the report and go on.
7. **Tests that assumed a default author session** were updated on the security branch, but tests added after it on the starting commit's line were not. Expect failures in `studio_tests/` and `tests/` that mention permissions or `release_inactive`; fix the test setup, not the rule.

## 6. Demo identities

Finance code hard-codes subject names (`studio_lab/finance.py:33-38`, `:83-89`). Change those checks to use permissions. On `main` the runtime already seeds the subjects `author`, `approver`, `publisher`, `grant_admin`, `reviewer`, `observer` and `supervisor`. Read their permissions first, reuse a seeded subject wherever it fits a demo role, and add only what is missing. All five identities need a Finance grant row, created by `provision()` (`finance.py:64-77`); a reviewer's row needs approval level `DEMO-ZCAF-1`. The five demo roles and the permissions each must end up with:

| Identity | Role in the demo | Permissions |
|---|---|---|
| `developer` | Runs the SDK quickstart; imports the exported project | `read`, `submit` |
| `analyst` | Builds, tests and submits the workflow | `read`, `author`, `publish` |
| `release-owner` | Approves tools; activates what the analyst submitted | `read`, `approve_tool`, `activate` |
| `requester` | Submits a pricing request | `read`, `submit` |
| `reviewer` | Approves or returns | `read`, `review` |

"Submit for activation" in the demo's words is the code's `publish` action: it freezes a candidate. It is not the code's `submit`, which is a requester starting a run. "Activate" is the code's `activate`. No identity holds both `author` and `activate`.

## 7. The security fix that step 4 depends on

Without it, the analyst is stopped from activating only because the fixture lacks the permission, which proves nothing.

- File: `studio_lab/governance.py`.
- Defect: the rule "the publisher is not the author" fires only when `is_live(...)` is true, and the contract allows only values for which it is always false. `transition()` checks the `activate` permission but never who the authors were. The only test patches `is_live` to return true.
- Fix, part one: in `transition`, right after the record is loaded and before the status checks, refuse activation by any author:
  `if action == "activate" and actor in record["authors"]: raise Denied("independent_activator_required", ..., 403)`.
- Fix, part two: delete `is_live`, `_LOCAL_CONNECTIONS` and the `independent_publisher_required` branch in `publication()`. An author may still submit (publish); it is activation that needs a second person. Do this before adding the model adapter: a new model connection would otherwise make the old rule fire and block the analyst from submitting.
- Test: grant one identity both `publish` and `activate`, have it author and submit, and expect activation to return 403 `independent_activator_required`. No monkeypatching.

The earlier security review described two more fixes on this branch (an age limit for AI and rule receipts in a review; origin labelling). They are not part of the demo. Do not build them; list them in the report as not done.

## 8. Generated files: regenerate, never edit

| File | How to regenerate |
|---|---|
| `packages/eva-workflow-client/dist/` | `studio-ui/node_modules/.bin/tsc -p packages/eva-workflow-client` |
| `studio-ui/src/tokens.css` | `scripts/design_tokens.py` |
| API docs | `.venv/bin/python scripts/build_api_docs.py --output studio-ui/dist/api-docs` |
| `artifacts/` | `.venv/bin/python scripts/build_sdk.py --ui-directory studio-ui/dist --output <temp folder>` |
| `examples/finance_review/workflow.business.bundle.json` | `python -m examples.finance_review.business <new path>` (it refuses an existing file; write to a new path and replace). A test compares this file |
| other `examples/*/workflow*.bundle.json` | the example's `build_bundle.py` |

Do not regenerate `provenance/m1-acr/scorecard.json` or touch `examples/m1-authoring/acr.declaration.json`; a test compares the second byte for byte.

## 9. Run the Studio locally

```sh
uv pip install --python .venv/bin/python --no-deps -e packages/eva-workflow-sdk
EVA_STORE_MAC_KEY_FILE="$PWD/.demo-tmp/store-mac.key" \
  .venv/bin/python -m studio_lab.server --port 8787 --review-fixtures   # use --demo once it exists
```

Foreground only, on `127.0.0.1`. Stop it when you are done and check the port is free. The UI dev server is `vite --host 127.0.0.1 --port 5173` from `studio-ui/`.

SDK commands (`packages/eva-workflow-sdk/src/eva_workflow_sdk/cli.py:260-330`): `validate`, `pack`, `compare`, `diff`, `generate-types`, `generate-client`, `inspect`, `init`, `doctor`, `compare-releases`, `check-lock`, `test`, `dev`.

## 10. Conventions

- The repository has no `AGENTS.md` or contributing guide. Style is in `pyproject.toml`: ruff, line length 100; mypy strict on `src` and `qualification`.
- The test suites forbid sockets, DNS and child processes (`studio_tests/conftest.py`). Keep new tests inside that rule.
- New Python dependencies go in `pyproject.toml` and `uv.lock` through `uv add`, in this repository only. List each one in the report with its licence.
