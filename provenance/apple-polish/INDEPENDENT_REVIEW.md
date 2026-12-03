# Independent EVA Studio polish review

11 November 2026. I inspected the accepted desktop and 390px Builder, pending review, rejected review and completed run screenshots from `20261111T222556Z-8a635248`. Those images establish the previous design. I reviewed the revised source against the workspace direction, design tokens, interaction contract and pilot handoffs. [Accepted browser evidence](../automated-acceptance/20261111T222556Z-8a635248/chrome) · [Design direction](DIRECTION.md) · [Interaction contract](../../UX-CONTRACT.md)

## Findings resolved in source

| Impact | Finding and correction |
| --- | --- |
| Medium | The accepted 390px Builder cut off library actions inside its fixed-height panel. The narrow layout now puts those actions in document flow, with 44px catalog and flow-control targets. History and run input grids now define narrow tracks explicitly, with room for long workflow names and IDs. [Stylesheet](../../studio-ui/src/styles.css) |
| Medium | Hover rules initially overrode immediate pressed feedback on library, history and review rows. The shared active rule now takes precedence, and primary actions keep their darker press color. Focus retains a visible outline and selection keeps a distinct indicator. [Stylesheet](../../studio-ui/src/styles.css) |
| Low | A review-to-history handoff could leave a stale focus flag if a user opened History while the request was pending. The completed handoff now drives focus to the History heading independently of the view change. The separate review acknowledgement effect still focuses only the locally recorded outcome. [Workspace](../../studio-ui/src/App.tsx) · [Review inbox](../../studio-ui/src/ReviewInbox.tsx) |
| Low | The accepted review queue relied heavily on opaque packet IDs to distinguish repeated submissions. It now shows UTC submission time with the full ID still available. Review and run details retain digests, exact field values and focusable JSON. Source receipt verification follows the existing runtime's run, content digest and release checks. [Review inbox](../../studio-ui/src/ReviewInbox.tsx) · [Receipt runtime](../../studio_lab/runtime.py) |

## Runtime and accessibility review

The Builder retains React Flow drag, keyboard movement and the form alternative for connecting steps. It also refits when the measured canvas width crosses 480px, addressing the cropped graph in the accepted narrow screenshot. The draft action labels, API & SDK save action, published run version, busy guards and run submission keys remain available to their existing callers. The Test run panel groups scenario and JSON inputs with durable submission. History exposes the selected run and its executed steps, with distinct pending, approved, rejected and blocked states.

Review remains a server-authorized decision on the exact packet. An authorized reviewer must enter a reason. Refresh failure retains the reason and disables decisions until freshness is restored. The request fingerprint still binds the packet, digest, action and exact reason to the retry key. A recorded approval and completed execution remain separate. An uncertain run points to retained evidence before a new attempt. [Workspace](../../studio-ui/src/App.tsx) · [Review inbox](../../studio-ui/src/ReviewInbox.tsx)

Measured token pairs include foreground on white at 15.17:1, muted text on chrome at 6.03:1, muted text on the selected surface at 5.64:1, focus on the canvas at 5.44:1, the input boundary on white at 3.11:1 and graph lines on the canvas at 4.24:1. Selected rows use a contrasting marker and text alongside the pale border. Separate stylesheet rules cover reduced motion, reduced transparency, increased contrast and forced colors. These measurements cover declared palette pairs. [Tokens](../../studio-ui/src/tokens.css) · [Stylesheet](../../studio-ui/src/styles.css)

## Verification

- TypeScript and whitespace checks passed. The updated browser runners passed JavaScript syntax checks.
- The existing offline run inspector check passed eight states, including expiry, rejection, blocked continuation and uncertain outcomes. The new offline renderer passed 15 markup checks and five stylesheet source assertions.
- All 496 files in the preservation manifest matched their recorded SHA-256 digests. [Preservation manifest](preserved-before-sha256.json)

Chrome stopped before opening a page in this session. The 1440px, 1280px and 390px appearance, graph framing, rendered overflow, keyboard paths, computed focus and appearance preferences, and axe results for the revised build remain pending. The foreground acceptance command adds seven checks and six axe scans to the prior 15 checks and 12 scans. [Verification handoff](VERIFICATION.md)
