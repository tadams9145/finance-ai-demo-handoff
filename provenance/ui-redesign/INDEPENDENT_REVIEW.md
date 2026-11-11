# Independent EVA Studio redesign review

11 November 2026. Source review and offline checks passed for the redesign. Chrome acceptance is pending for the redesigned build.

I inspected the compact workspace frame, Builder, Review inbox, and the shared run and receipt inspector against [DESIGN.md](../../DESIGN.md), [UX-CONTRACT.md](../../UX-CONTRACT.md), and the Studio API. The [earlier desktop Builder](../milestone2b/browser-studio/studio-desktop.png) and [accepted review packet](../automated-acceptance/20261111T214249Z-822bbf88/chrome/reviewer-packet.png) supplied historical comparison evidence. The redesign was reviewed in source. This session did not open Chrome, start a server, or access the demo on port 8808.

## Design and workflow

| Area | Source review |
| --- | --- |
| Workspace and Builder | The 56px product bar and 52px rail give the dotted canvas the main workspace. Category names and glyphs identify steps in the neutral palette. Named disclosure buttons control the library, inspector, and Test run panel. The narrow stylesheet wraps the header, changes the rail to labeled controls, and puts configuration and test inputs in document flow. |
| Authoring and run submission | The draft, revision conflict, undo, validation, and publish code paths are preserved. Graph movement and connections remain available through keyboard movement and form controls. The review caught enabled authoring controls in read-only sessions. Validation, undo, and configuration now honor the author grant while the canvas and contract remain inspectable. Both run actions check the submit grant. Test runs submit against the published release. The attempt key survives a failed acknowledgement for the same release and exact input text. Status polling reads the saved run and stops without resubmitting work. |
| Review and permission boundaries | The inbox surfaces exact proposal fields, their origins, expiry, the packet and release digests, and source receipts. It distinguishes decision acknowledgement from the run outcome. The decision handler checks review permission, independence, expiry, and refresh state, and the API remains the authority. A failed refresh retains the reason and disables decisions. A lost response retains the key for the same packet, digest, action, and reason across same-identity view changes. The identity dialog remasks its input after close or success. |
| Run history and evidence | Builder and history share the run inspector. Queued and recovering runs expose current state and refresh, while awaiting review, rejection, expiry, and blocked execution have distinct text. The uncertain-outcome state directs users to retained evidence before another run. Long JSON is available in focusable scroll regions. |
| Keyboard and visual accessibility | Native buttons, Radix tabs, selects and dialogs, focus indicators, descriptive labels, status messages, hidden panel semantics, reduced-motion rules, and forced-colors rules are present in source. Review validation focuses the reason field. A locally acknowledged decision transfers focus to its recorded heading. |

## Verification

| Check | Result |
| --- | --- |
| Static UI contract audit, strict mode | Zero findings, unresolved items, warnings, or errors. |
| Mechanical UI scan | Zero findings under `studio-ui/src`. |
| `node scripts/pilot_ui_check.mjs` | Eight actual `RunInspector` states passed offline React rendering, including expiry, blocked continuation, and unknown outcome. |
| `scripts/design_tokens.py --check` and `git diff --check` | Both passed. |
| Contrast of generated palette pairs | Foreground on white 15.46:1, muted text on the selected surface 5.45:1, focus on white 6.21:1, input outline on white 3.16:1, and graph lines on the canvas 3.50:1. Category and semantic text pairs tested at 5.94:1 or higher. |
| Preservation fingerprint check | All 184 files in [the before manifest](preserved-before-sha256.json) matched. |

The fresh Chrome run needs to confirm desktop and 390px layout, document overflow, focus and scrolling in the redesigned panels, the authored select popup, reviewer keyboard decisions, lost-acknowledgement replay, and the axe results. The [handoff](../../UI_REDESIGN_HANDOFF.md) identifies the isolated build and acceptance command.
