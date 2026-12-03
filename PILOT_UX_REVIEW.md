# Offline pilot UI review

11 November 2026. Review scope: the existing author/reviewer journeys, readable
waiting/approved/rejected/blocked outcomes, and the documented restart rehearsal.
This review preserves the existing visual design and does not add product features.

## Confirmed finding and correction

An approved result correctly displayed **Review approved**, but its shared result
footnote still said **Saved for review**. This contradicted the completed decision
and could make a reviewer think another approval was required.

The actual `RunInspector` component was compiled into a disposable Node bundle
and rendered with React's server renderer. The fail-first output in
`provenance/pilot/ux/rendered-before.txt` demonstrates the contradictory text.
The footnote now says **Saved after independent review** for approved results;
legacy review-pending results retain **Saved for review**. No execution or
authorization behavior changed.

`scripts/pilot_ui_check.mjs` checks six rendered states: approved, legacy pending,
awaiting review, rejected, stale-source blocked, and unknown outcome. It verifies
that terminal and waiting states do not suggest an active next step, rejection
does not imply a result, waiting directs users to Review inbox, and uncertain
outcomes direct users to inspect evidence before starting another run. This is
component rendering, not a browser, keyboard, layout, or accessibility test.

## Browser rehearsal and remaining acceptance gate

One normal run of `scripts/approval_browser_check.mjs` attempted an owned
foreground backend at `127.0.0.1:8801`, from this experiment directory, using
`.venv/bin/python -m studio_lab.server --port 8801 --database <temporary-path>
--ui-directory provenance/pilot/ui --review-fixtures`.
The child exited before readiness. No browser journeys or accessibility scans
ran; the failed report is retained under `provenance/pilot/ux/before/` and console
output is in `browser-before.txt`. The task's separate startup inspection identified
the workstation sandbox's local-bind restriction. No escalation or alternate
listener mechanism was attempted. Port 8801 was checked with `lsof` and had no
listener after the attempt. The temporary workspace was removed by the harness.

The approval harness now accepts `STUDIO_BROWSER_OUTPUT_DIR` and
`STUDIO_BROWSER_UI_DIR`, matching the other harnesses, so a new rehearsal does not
overwrite earlier evidence. It includes the approved-footnote regression and
records bounded startup failure categories and successful port closure. Startup
diagnostics do not include fixture codes or raw child output.

Fresh browser, keyboard, 390px layout, and axe acceptance remains pending in an
environment that permits the documented loopback server. Historical milestone 2B
browser evidence remains intact but is not claimed as a fresh verification of this
patch. To run the pending gate:

```sh
STUDIO_BROWSER_EXECUTABLE='/Applications/Google Chrome.app/Contents/MacOS/Google Chrome' \
STUDIO_BROWSER_PORT=8801 \
STUDIO_BROWSER_OUTPUT_DIR=provenance/pilot/ux/browser-final \
STUDIO_BROWSER_UI_DIR=provenance/pilot/ui \
node scripts/approval_browser_check.mjs
```

## Completed checks

| Check | Result | Evidence in `provenance/pilot/ux/` |
| --- | --- | --- |
| Actual shared component rendering | Six states passed after the fail-first correction | `rendered-after.json` |
| TypeScript UI check | Passed | `typecheck.txt` |
| Isolated production UI build | Passed; default `studio-ui/dist` unchanged | `ui-build.txt` |
| Strict static UI contract audit | Zero findings | `ui-audit.json` |
| Changed-file formatting | Passed | `format.txt` |
| Design token consistency | Passed; design and tokens unchanged | `design-tokens.txt` |

Commands: `node scripts/pilot_ui_check.mjs`, `npm --prefix studio-ui run typecheck`,
`npm --prefix studio-ui run build -- --outDir ../provenance/pilot/ui`,
`studio-ui/node_modules/.bin/prettier --check studio-ui/src/App.tsx scripts/approval_browser_check.mjs scripts/pilot_ui_check.mjs`,
and `.venv/bin/python -B scripts/design_tokens.py --check`.
The static audit used the installed `audit_project.py` with `--mode strict` and
`--output provenance/pilot/ux/ui-audit.json`.

The palette, shared controls, existing default build, previous provenance,
original fixture, existing databases, and user-owned services were preserved.
