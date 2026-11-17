# Shared baseline and agent worktrees

## Current integration checkpoint

The user authorized integration after custom-logic delivery. Local `develop` now
includes reviewed `d9e1814` (SDK/runtime 0.10.0, C0–C3 and offline P1–P5).
The integration checkout is
`/Users/tyler.a.adams/Developer/ecolab/eva-workflow-studio-worktrees/develop-integration`.
Use `git rev-parse develop` for its latest commit, which also includes follow-through
documentation and subsequently reviewed additions. Independent agents should create
their own new worktrees from `develop`; existing worktrees are not automatically updated.

The feature checkout `custom-logic-complete` retains final-r3 packages and UI under
its ignored `build/` directory. A new worktree does not receive these artifacts or
installed dependencies. Original Finance artifacts and demo databases remain at
their prior paths. All owned demo/test listeners were closed at this checkpoint.

No remote is configured. The user selected **Keep local for now**, so no push is
pending in this assignment. Local integration includes the reviewed custom-logic
baseline and isolated ACR comparison, but it is not a remote backup. A future push
requires an approved destination. The original setup record below is historical; its old preview and
pre-implementation branch descriptions are not current service or delivery claims.

## Original setup record

17 November 2026. Local collaboration setup for EVA Workflow Studio.

## Repositories and branches

- Primary repository:
  `/Users/tyler.a.adams/Developer/ecolab/eva-workflow-studio-lab`
- Shared local baseline: `develop`.
- Preserved original checkout: `codex/visual-workflow-experiment`.
- Dedicated custom-logic checkout:
  `/Users/tyler.a.adams/Developer/ecolab/eva-workflow-studio-worktrees/custom-logic`
- Dedicated custom-logic branch: `codex/custom-logic-integration`.
- Fixed starting checkpoint: `baseline/pre-custom-logic-20261117`.

The local baseline contains the completed Finance/SDK work and all four custom-
logic planning documents. `82347e3` introduced those documents. The subsequent
collaboration-setup commit adds this guide and updates the kickoff location.
Use the tag or `git rev-parse develop` to obtain the complete setup checkpoint.
This setup does not implement custom logic.

At setup time there is no configured remote. Searches of repositories available
through the connected GitHub installation found no EVA match. Local branches and
worktrees do not establish a remote backup. A destination URL or the owner/name
for a new private repository is still required before pushing. Do not invent an
organization or upload this project to an unrelated repository.

## Start the custom-logic session

Open the dedicated checkout as the new session's workspace. Read
`docs/CUSTOM_LOGIC_KICKOFF_PROMPT.md` there. Confirm:

```sh
git status --short --branch
git rev-parse HEAD
git log -1 --oneline develop
git worktree list
```

The initial integration branch and `develop` point to the same setup commit.
Later feature commits belong to the integration branch until reviewed and
integrated. Do not have independent sessions edit the primary checkout or use
`develop` itself for feature work. Coordinated subagents within the custom-logic
session follow the implementation plan's exclusive file ownership.

## Another independent agent

Create one branch and directory for each independent task. For example, from
the primary repository, if neither branch nor directory already exists:

```sh
git worktree add -b codex/another-task ../eva-workflow-studio-worktrees/another-task develop
```

Replace `another-task` with the actual task name. Record the starting commit.
Do not force-reset an existing branch or reuse a directory with someone else's
changes. Before integration, inspect each worktree's status and commit its owned
work. One integration owner reviews and merges completed branches into `develop`;
agents should not concurrently advance that shared reference. Keep the fixed
baseline tag unchanged as `develop` advances.

## Local dependencies, artifacts and data

A worktree contains tracked files only. It does not copy `.venv`, `node_modules`,
ignored build outputs, database files or a running browser's unsaved draft.
Keep existing data/artifacts at their original paths. Fresh worktrees need their
own writable environments and output directories using locally available
dependencies; registry downloads remain outside this offline experiment.

Do not blindly reuse the original Python environment: editable installs may
resolve source from the primary checkout. Verify Python import paths and Node
build paths before attributing test results to an agent's branch. Use isolated
environments or an explicitly verified source-path setup. Installed-consumer
qualification still requires the packaged artifacts in an external project.

Accepted Finance artifacts remain in the original checkout's ignored `build/`
directory. These are local retained inputs, not files remote agents can assume
will arrive through Git. Remote execution needs a separately supplied offline
artifact/dependency transfer or a reproducible build with approved dependencies.
Do not commit databases, local identities or whole dependency environments to
make a worktree appear self-contained.

## Preserve the active preview

The current preview was started from the primary checkout on loopback port 8853,
using a separate database under
`/tmp/eva-studio-preview-20261117-htwmiw32/workspace/` and the accepted UI build.
Its lifecycle is independent of these worktrees. Recheck port/process ownership;
do not restart, replace or kill it as part of branch setup. Other test services
must use verified-unused ports and task-owned foreground process handles.

## Remote setup remains pending

Once the destination is supplied, inspect its branches/history and access before
adding it as `origin`. Preserve existing remote history. Push the reviewed
baseline to the agreed shared branch with ordinary non-force Git operations and
verify the remote commit matches. Publish the integration branch/tag only to
that same approved destination as needed. Do not substitute contents-API uploads
that lose this repository's commit history.

After successful push, record the actual URL and verified commit in this guide.
Remote agents should fetch the agreed branch before creating their worktrees;
local agents may keep using `develop` while remote setup is pending. Until that
verification occurs, describe this setup as local-only.
