# EVA Studio — precision workspace

This pass applies the actual local `apple-design` skill at
`/Users/tyler.a.adams/.codex/skills/apple-design/SKILL.md` to an existing desktop
workflow product. Every contributing agent must read that file, the workstation
AGENTS.md, DESIGN.md and UX-CONTRACT.md. No alternative aesthetic skill replaces it.

## Shared direction

Calm, precise, confident. The workflow is the workspace; application chrome helps
people understand and act on it. Use a system-font hierarchy, disciplined spacing,
clear alignment, solid light surfaces, restrained depth and one purposeful blue
selection/focus accent. Preserve charcoal primary actions. Category color is a
small semantic aid. Keep technical identifiers available at a quieter level.

Create a visible improvement across every screen, not a palette-only restyle.
Refine the shell, node proportions, inspector grouping, review reading order,
history rows, evidence and API workspace into one product. Use consistent compact
desktop controls with usable touch targets on narrow review screens. Primary
actions and current state should be obvious without filling the page with badges.

Apply the skill through immediate press feedback, predictable spatial grouping,
stable controls, native keyboard behavior and purposeful, interruptible feedback.
React Flow retains ownership of direct manipulation. Do not add custom physics or
animation to graph dragging. Use solid surfaces by default; do not add decorative
glass. Respect reduced motion, reduced transparency and increased contrast
independently. No remote assets, fonts, packages or telemetry.

Preserve all runtime semantics and entered values, especially independent review,
required reasons, uncertain acknowledgements, retry keys, published versions,
server-owned permissions and exact proposals/results. No fictitious autosave,
integrations, collaboration or metrics. Keep acceptance-accessible labels stable.

## Ownership

- Design/system: DESIGN.md, tokens.css via scripts/design_tokens.py, styles.css,
  components/ui/*.tsx. Sole owner of global styling and shared primitives.
- Builder: App.tsx and WorkspaceFrame.tsx. Own all markup in App, including its
  embedded run/history/API surfaces. Coordinate supporting-screen suggestions.
- Supporting screens: ReviewInbox.tsx plus supporting-screen review and precise
  markup proposals to the Builder owner. Do not edit App.tsx or global styles.
- Verification: new scripts/apple_polish_* files and new offline evidence only.
  Preserve existing acceptance assertions; propose necessary harness edits to root.
- Independent review: read-only source/design audit; findings sent to owners.
- Root: integration, UX-CONTRACT.md if needed, build/manifest, final checks,
  preservation and handoff. No competing edits to agent-owned files.

## Verification boundaries

Current baseline is the passed 20261111T222556Z-8a635248 acceptance run: 15 browser
checks, 12 axe scans, installed SDK consumers. Those are historical results, not
proof for this change. Preserve all existing provenance and accepted builds.
The new output is provenance/apple-polish/ui with a new manifest.

User-owned services on 8808 and 8812 must remain untouched. This session previously
blocks loopback listeners/connections. Do not try another tool to bypass that.
Permitted file-based component rendering may provide clearly labelled offline
visual evidence; it does not replace server-backed acceptance. If browser process
launch is also denied, stop at that boundary and report it accurately.

Inspect desktop (1440), laptop (1280), and narrow (390) screenshots if permitted.
Check long content, zoom/overflow, focus, keyboard, disabled/error states and all
major surfaces. Existing acceptance remains the final foreground user command.
