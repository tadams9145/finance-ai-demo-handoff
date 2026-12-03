# Canvas drag performance

## Findings and fix

The previous App held transient dragPositions in top-level state. Every pointer
update rendered the whole workbench, regenerated all node objects/data and rendered
all custom node contents. Selection also opened the inspector during pointer-down,
which could resize the canvas and trigger its narrow-width fit behavior.

WorkflowCanvas now owns transient controlled nodes using React Flow's installed
applyNodeChanges implementation. Unchanged nodes retain object identity, node
content is memoized independently of position, and the workbench receives only
completed position batches. Release creates one local edit/Undo snapshot; keyboard
movement still commits immediately. A no-op release does not dirty the draft.
Selection while dragging does not open the inspector. Explicit clicks still do.
Camera fitting depends on mounting, node count and width threshold, never position.
Live positions survive status refreshes; completed edits reconcile from the draft.

No new dependency, CSS movement animation, spring, pointer debounce, server, SDK
or database changes were introduced. Installed React Flow 12.12.1 source was used
to verify position-change, measurement and viewport callback behavior offline.

## Verification

- 252 guarded Studio tests passed.
- Eight existing run-state renders and 15 component-state renders passed.
- The canvas regression covers 120 immediate updates, stable stationary-node and
  moving-content identities, zero document commits during a drag, one completed
  batch, multi-node positions, async refresh, Undo, keyboard moves, read-only
  behavior, measurement and deletion. See provenance/drag-performance/canvas-state.json.
- TypeScript, formatting and the isolated production build passed.
- Live pointer/frame behavior remains unverified in this restricted session.
  Source evidence is not an FPS measurement or proof that all flashing is resolved.

The last Apple polish foreground run, 20261111T225834Z-e91d2554, reports passed.
Its build and evidence are preserved; that result does not validate this change.
The user-owned preview on 8814 (PID 95099 when inspected) still serves that build.

## Closeout attempt — 12 November 2026

[Full runner report](provenance/automated-acceptance/20261112T033006Z-c702b540/report.json):
preflight and installed Python service, TypeScript service and Python supplier
SDK consumers passed over loopback HTTP. Chrome closed during launch, before any
page, drag assertion, screenshot or axe scan. Aggregate acceptance remains failed;
cleanup passed and the owned test port 8810 closed. No workaround was attempted.

The previously accepted polish screenshots were inspected at desktop (1440),
laptop (1280) and narrow reviewer (390) widths. These images show a coherent,
legible baseline without visible overlap; they do not establish the optimized
build's drag smoothness or frame rate. Current build fingerprints still match.

The user-owned optimized preview on port 8816 was already running when inspected.
Use that preview without restarting or repointing it. The remaining closeout is
one successful full foreground run, inspection of its new screenshots and
`chrome/canvas-drag.json`, and correction of any confirmed defects.

## Foreground acceptance

```sh
cd /Users/tyler.a.adams/Developer/ecolab/eva-workflow-studio-lab
.venv/bin/python -B scripts/pilot_acceptance.py \
  --ui-directory provenance/drag-performance/ui \
  --build-manifest provenance/drag-performance/build-sha256.json \
  --check-redesign --check-apple-polish
```

All existing assertions remain. The Builder check now exercises real pointer
movement, stable camera/neighbor positions, hidden-inspector retention and single
Undo. It records frame intervals and stationary content mutations in
chrome/canvas-drag.json. Frame timing depends on the foreground host and includes
automation overhead. Existing SDK, accessibility, approval and recovery checks
still run against the same isolated task-owned test workspace.

## Open the optimized preview

The existing 8814 service is untouched. The optimized preview was already running
on 8816 when inspected on 12 November. Open it directly while available. The
following is a startup recipe only when 8816 is free; do not start a duplicate:

```sh
cd /Users/tyler.a.adams/Developer/ecolab/eva-workflow-studio-lab
eva_drag_workspace=$(mktemp -d /tmp/eva-drag-preview.XXXXXX)
.venv/bin/python -B -m studio_lab.server \
  --port 8816 \
  --database "$eva_drag_workspace/workspace.sqlite" \
  --ui-directory provenance/drag-performance/ui \
  --review-fixtures
```

Open http://127.0.0.1:8816. Keep the terminal open; Ctrl-C stops this preview.
New and historical builds, manifests and evidence remain separate.
