# Studio and Finance Desk static audit

## Run from the repository root

```sh
.venv/bin/python -B scripts/frontend_audit.py . --mode strict
.venv/bin/python -B -m pytest -q -p no:cacheprovider studio_tests/test_frontend_audit.py
```

The default manifest scans `studio-ui/src` and `apps/finance-review-desk/frontend/src`
and reads `DESIGN.md` and `UX-CONTRACT.md`. The report prints to stdout. Use
`--output FILE` to also write it to a fresh path. The manifest's `offlineFrontend`
command is the separate typecheck, test and build rehearsal. Use a fresh output
directory when repeating that rehearsal. The static audit reads its command
declaration and checks that the named consumer and failure-path evidence files
exist.

The adapter requires the local `audit_project.py` from the Apache-2.0
`frontend-design-premium` 1.4.0 distribution. It verifies the source SHA-256
`67fd35597c85a2f37dd3c566f0bd79768cbe059114edcf28074fc5afa3e0ce68` before compiling
the single corrected call in memory. Supply `--upstream /path/to/audit_project.py`
when that exact version is stored outside the default local cache. To run the
regression tests with that copy, set `EVA_FRONTEND_AUDIT_UPSTREAM` to the same path.
The two parser regression cases skip when the local copy is absent and no path is
provided. The hash rejection test uses a local fixture.

## Parser failure and repair

The original scanner stayed at a slash in each nested route template, at `App.tsx:61`
and `BusinessDesk.tsx:55` in Finance Desk. Its lookahead classified the slash using
a prefix truncated to the current cursor. The branch that consumes a regex
classified the same slash using the full prefix and rejected it. The lookahead
returned the same position on every iteration. A quoted string followed by division
reproduces the same loop. The adapter gives the lookahead the same context as the
consuming branch. Both repros run under a five-second deadline and assert the
original strict findings for a genuinely actionless button, a form without
`noValidate`, a textarea without the expected attribute or inline style, and a
native select that conflicts with the configured owner. A regex containing a
button-like string produces zero extra findings.

## Pre-UI-final snapshot

The strict run finished in 0.348 seconds across 33 Studio and 20 Finance Desk
source files. Inputs and their SHA-256 digests are in
[`audit-inputs-pre-ui-final.json`](audit-inputs-pre-ui-final.json). Strict mode
returned 1 with five raw errors in
[`audit-strict-pre-ui-final.json`](audit-strict-pre-ui-final.json).

| Raw finding | Source review |
|---|---|
| `affordance.actionless-button` at Desk `ui.tsx:26` | Shared `Button` spreads the caller's props onto the DOM button. A TSX syntax-tree walk located 55 Desk `<Button>` call sites. Fifty provide `onClick`, four submit an enclosing form with `onSubmit`, and one receives its action from Radix `Dialog.Close asChild` at `ui.tsx:188`. |
| `form.textarea-resize-missing` at Desk `BusinessAssessment.tsx:460`, `BusinessDossier.tsx:392`, `BusinessDossier.tsx:567` and `DeskDetails.tsx:413` | Desk `main.tsx:4` imports `styles.css`. Its `textarea` rule at lines 406–409 supplies `min-height: 100px` and `resize: none` to all four controls. The rule checks JSX attributes and inline styles. |

Review found false positives for all five raw findings. An independent TSX
syntax-tree inventory also matched the scanner's locations for all literal form,
button, textarea, select and input elements in both trees. Browser, axe, keyboard
and visual qualification remain pending.
