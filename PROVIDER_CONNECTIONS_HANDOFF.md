# Provider identities and connection inspection

## Current result

Implemented in the isolated `provenance/provider-connections/ui` build. The running
8814 and 8816 previews retain their previous builds and databases.

- Official local Azure Functions and Snowflake SVG artwork appears in the step
  library, workflow nodes, step inspector and selected connection endpoints.
- Shared exact-ID identity resolution separates Microsoft Azure, Snowflake and
  local/scripted fixtures; unknown providers remain neutral APIs. No emoji icons.
- Provider filtering combines with search, uses one Local option and only includes
  providers present in the catalog. All provider identities remain synthetic.
- Selecting a step highlights adjacent execution paths. Pointer or keyboard edge
  selection and an inspector dropdown expose endpoints, exit and actual mappings.
  Paths with no directly mapped fields say so. Execution order is not data lineage.
- Nested field paths retain literal segments; connection IDs cannot collide on
  hyphenated step IDs. Read-only inspection does not create edits or Undo entries.
- Existing permissions, publication/review semantics and pointer-local drag state
  are preserved. Historical receipt metadata remains honest about source origins.

AWS is not in the SDK connection contract; the UI does not advertise an available
AWS connector. Provider artwork is locally bundled with vendor source URLs and
notices in `studio-ui/src/assets/providers/README.md`. No new framework/dependency,
remote font, runtime CDN, telemetry or live external integration was added.

## Verification

252 Studio tests, 23 offline component states, five stylesheet assertions,
provider/mapping regressions, 11 canvas-state cases, TypeScript, production build,
formatting, DESIGN lint and the strict static audit passed. The canvas regression
covers 120 pointer updates with zero document commits during the drag.

The full foreground runner passed preflight and all three installed SDK consumers
over loopback HTTP. Chrome closed during launch before any browser assertion or
screenshot. Aggregate acceptance is NOT PASSED. No environment workaround was
attempted. Cleanup passed and the task-owned port 8810 closed.

- [Full attempt](provenance/automated-acceptance/20261112T153604Z-62e6f394/report.json)
- [Verification summary](provenance/provider-connections/verification-summary.json)
- [Source/build manifest](provenance/provider-connections/build-sha256.json)
- [Independent review](provenance/provider-connections/INDEPENDENT_REVIEW.md)

The 46 manifest entries match. All 550 protected historical build/evidence files
remain unchanged. The original fixture and user-owned databases/services were not
modified. No new screenshot or measured drag smoothness is claimed.

## Finish browser acceptance

Run in a permitted foreground terminal:

```sh
cd /Users/tyler.a.adams/Developer/ecolab/eva-workflow-studio-lab
.venv/bin/python -B scripts/pilot_acceptance.py \
  --ui-directory provenance/provider-connections/ui \
  --build-manifest provenance/provider-connections/build-sha256.json \
  --check-redesign --check-apple-polish
```

Existing 22 browser groups, 18 axe scans and the drag check remain intact. Four
additional provider groups cover bundled assets, combined filtering/search,
keyboard and pointer connection selection, actual mapping details and narrow
layout. Inspect the resulting `chrome/provider-connections-desktop.png`,
`chrome/provider-connections-mobile.png`, other existing viewport screenshots and
`chrome/canvas-drag.json`. Only a passed run and actual visual inspection close
the live verification gate. Duplicate Local grouping currently has source review
but no dedicated interaction fixture with both local connection types.

## Open the new preview

Port 8818 was free when checked. Keep existing previews intact and start this
separate foreground process with a disposable synthetic workspace:

```sh
cd /Users/tyler.a.adams/Developer/ecolab/eva-workflow-studio-lab
eva_provider_workspace=$(mktemp -d /tmp/eva-provider-preview.XXXXXX)
.venv/bin/python -B -m studio_lab.server \
  --port 8818 \
  --database "$eva_provider_workspace/workspace.sqlite" \
  --ui-directory provenance/provider-connections/ui \
  --review-fixtures
```

Open http://127.0.0.1:8818. Keep the terminal open; Ctrl-C stops this preview.
Use the process-specific fixture codes printed there, without copying them into
source or evidence. The existing page at 8816 continues showing the previous UI.
