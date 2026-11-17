---
version: alpha
name: EVA Studio
description: A compact visual workflow editor with a readable trail from each run to its saved evidence.
colors:
  primary: "#252a32"
  primary-hover: "#353c47"
  primary-press: "#171c25"
  foreground: "#202632"
  background: "#f4f6f9"
  surface: "#ffffff"
  chrome: "#f8f9fb"
  muted: "#566071"
  border: "#dce1e8"
  input-border: "#798596"
  subtle: "#edf0f4"
  hover: "#e9edf3"
  pressed: "#dce3ed"
  selected: "#eaf2ff"
  selected-border: "#a8c1ea"
  selected-ink: "#214e95"
  focus: "#2a60bc"
  canvas: "#f1f4f8"
  canvas-dot: "#c8d0dc"
  graph-line: "#687588"
  success: "#226348"
  success-surface: "#eff8f2"
  danger: "#a42f3f"
  danger-surface: "#fcf1f3"
  warning: "#80551a"
  warning-surface: "#fdf6e8"
  category-api: "#355b92"
  category-api-surface: "#eef3fc"
  category-data: "#366561"
  category-data-surface: "#edf5f4"
  category-model: "#624597"
  category-model-surface: "#f2edfb"
  category-condition: "#7b561c"
  category-condition-surface: "#fbf3e4"
  category-review: "#8a4165"
  category-review-surface: "#faeef5"
  category-publish: "#4d596d"
  category-publish-surface: "#edf0f6"
  scrollbar-thumb: "#8d8d97"
  scrollbar-track: "#f4f4f7"
  scrollbar-hover: "#686873"
  scrollbar-active: "#51515c"
typography:
  sans:
    fontFamily: 'system-ui, -apple-system, BlinkMacSystemFont, "Segoe UI", sans-serif'
  mono:
    fontFamily: '"SFMono-Regular", Consolas, "Liberation Mono", monospace'
rounded:
  DEFAULT: "0.5rem"
  node: "0.8125rem"
  panel: "1rem"
spacing:
  control: "0.5rem"
  product-bar: "3.75rem"
  rail: "3.625rem"
  library: "15rem"
  inspector: "20rem"
components:
  button:
    backgroundColor: "{colors.primary}"
    textColor: "{colors.surface}"
    rounded: "{rounded.DEFAULT}"
  hovered-primary:
    backgroundColor: "{colors.primary-hover}"
    textColor: "{colors.surface}"
  pressed-primary:
    backgroundColor: "{colors.primary-press}"
    textColor: "{colors.surface}"
  pressed-control:
    backgroundColor: "{colors.pressed}"
    textColor: "{colors.foreground}"
  node:
    backgroundColor: "{colors.surface}"
    textColor: "{colors.foreground}"
    rounded: "{rounded.node}"
  outline-button:
    backgroundColor: "{colors.surface}"
    textColor: "{colors.foreground}"
  hovered-control:
    backgroundColor: "{colors.hover}"
    textColor: "{colors.foreground}"
  input:
    backgroundColor: "{colors.surface}"
    textColor: "{colors.foreground}"
  input-outline:
    backgroundColor: "{colors.input-border}"
  focus-outline:
    backgroundColor: "{colors.focus}"
  selected-row:
    backgroundColor: "{colors.selected}"
    textColor: "{colors.selected-ink}"
  selection-border:
    backgroundColor: "{colors.selected-border}"
  chrome:
    backgroundColor: "{colors.chrome}"
    textColor: "{colors.foreground}"
  code-block:
    backgroundColor: "{colors.chrome}"
    textColor: "{colors.foreground}"
  workspace:
    backgroundColor: "{colors.background}"
    textColor: "{colors.foreground}"
  secondary-control:
    backgroundColor: "{colors.subtle}"
    textColor: "{colors.foreground}"
  caption:
    textColor: "{colors.muted}"
  separator:
    backgroundColor: "{colors.border}"
  complete:
    backgroundColor: "{colors.success-surface}"
    textColor: "{colors.success}"
  error:
    textColor: "{colors.danger}"
    backgroundColor: "{colors.danger-surface}"
  pending:
    textColor: "{colors.warning}"
    backgroundColor: "{colors.warning-surface}"
  canvas:
    backgroundColor: "{colors.canvas}"
  canvas-dot:
    backgroundColor: "{colors.canvas-dot}"
  graph-line:
    backgroundColor: "{colors.graph-line}"
  api-category:
    backgroundColor: "{colors.category-api-surface}"
    textColor: "{colors.category-api}"
  data-category:
    backgroundColor: "{colors.category-data-surface}"
    textColor: "{colors.category-data}"
  model-category:
    backgroundColor: "{colors.category-model-surface}"
    textColor: "{colors.category-model}"
  condition-category:
    backgroundColor: "{colors.category-condition-surface}"
    textColor: "{colors.category-condition}"
  review-category:
    backgroundColor: "{colors.category-review-surface}"
    textColor: "{colors.category-review}"
  publish-category:
    backgroundColor: "{colors.category-publish-surface}"
    textColor: "{colors.category-publish}"
  scrollbar:
    backgroundColor: "{colors.scrollbar-track}"
  scrollbar-thumb:
    backgroundColor: "{colors.scrollbar-thumb}"
  hovered-scrollbar-thumb:
    backgroundColor: "{colors.scrollbar-hover}"
  active-scrollbar-thumb:
    backgroundColor: "{colors.scrollbar-active}"
---

# EVA Studio design

## Overview

EVA Studio is an English-language, local workbench for composing workflows, testing them with synthetic inputs, and inspecting committed evidence. The canvas is the primary work surface. Run history and Review inbox surface the same workflow names, run IDs, decision state, and evidence that the runtime records. Show timestamps in UTC.

`DESIGN.md` owns the tokens above. `scripts/design_tokens.py` generates `studio-ui/src/tokens.css`. The Tailwind adapter and application stylesheet consume those variables. `UX-CONTRACT.md` owns behavior and recovery.

## Colors

White editing and reading surfaces sit against cool gray application chrome. The canvas uses a slightly darker tone and a low-contrast dot grid to establish the boundary of the workflow. Primary actions use charcoal. Navigation, the active node, selected runs and packets, and keyboard focus use a restrained blue. Category color lives in the icon tile and small category label. Outcome colors accompany explicit text or icons.

## Typography

Use the local system sans-serif with automatic optical sizing and local monospace for code, contracts, and evidence identifiers. Page titles use a 26–32px scale with tighter tracking. Node titles and form labels carry medium or semibold weight, with normal tracking on body text and slightly more space on small category labels. IDs and timestamps sit at a quieter 12px scale. Use sentence case for controls and headings.

## Layout

A 60px desktop product bar carries EVA Studio, the workflow context, and primary draft actions. A 58px rail gives access to Builder, Run history, Review inbox, and API & SDK. In Builder the 240px library and 320px inspector flank the canvas. The dot grid, compact zoom controls, and stable node frames keep the graph readable while panning and dragging. Test run follows the editor in document flow. At narrower widths the inspector moves below the canvas. At phone widths navigation uses visible labels above the single-column workspace. Long configuration and evidence remain reachable through panel or document scrolling.

Review inbox pairs the packet list with a proposal reading surface, source evidence disclosures, and a decision form. Run history puts workflow name and run state first and uses the same evidence inspector as Builder. API & SDK groups workflow controls, local code examples, and definition actions with the same form and surface styles. Keep full identifiers and JSON available in context, with wrapping metadata and keyboard-scrollable code blocks.

## Elevation & Depth

Separate adjoining surfaces through tone and a thin border. Reserve shadow for graph nodes, zoom controls, menus, and dialogs. Use solid surfaces for editing, chrome, and overlays with text. A modal uses a dimming scrim to preserve orientation, with a more opaque equivalent for reduced transparency.

## Shapes

Use 8px control corners, 13px node corners, and 16px reading panel corners. Apply compact badges to consequential state and versions. Use a small glyph and text label for node categories.

## Components

Button, Input, Textarea, Badge, Select, Tabs, and Dialog are shared primitives. Controls respond immediately to a press and return to their resting appearance with a short color transition. Menu and dialog entry uses brief opacity feedback. Keep React Flow's direct manipulation and the keyboard and form alternatives to canvas dragging. Use visible keyboard focus, stable control sizing, 44px touch targets for narrow review actions, and readable disabled controls. Reduced motion keeps static state feedback. Reduced transparency increases the modal scrim opacity. Increased contrast strengthens outlines and selection boundaries independently. Preserve entered text through validation and request failures.

Provider identity uses the shared `provider-identity.tsx` registry and components.
Official, locally stored Azure Functions and Snowflake SVG assets retain their
proportions and brand colors on neutral icon tiles. Interface actions and workflow
concepts use Lucide SVGs, never emoji. Business action names lead, service names
follow, and synthetic/scripted execution is explicit. Unknown connections remain
neutral APIs; logos never imply a live or available integration. Provider color
must not replace execution status or selection colors.

Execution paths stay quiet by default; selection strengthens the relevant path
using the existing focus color. Connection inspection pairs source and destination
with the branch condition and actual field mappings. It reveals detail without
crowding every line. Keep labels readable, metadata wrap-safe and provider icons
at fixed dimensions. Do not animate edge particles or node geometry.

The interface icon library is the locally installed Lucide package. The shared
`workflow-icons.tsx` vocabulary maps scripted AI to BrainCircuit, conditions to
Split, saved results to Archive, human review to UserRoundCheck, local APIs to
SquareCode and generic data to Database. Reuse these meanings across the library,
canvas and inspectors. Node glyphs are 20px, library glyphs 18px and compact
controls 14–16px; Lucide uses a consistent 1.75 stroke. Neutral bordered tiles
separate semantic stroke colors from vendor logos. Icons beside visible text are
decorative and do not change accessible names; essential labels remain visible.

## Do's and Don'ts

- Mark the workspace as local and synthetic and identify scripted AI output where it appears.
- Show committed run state, including queued work and a decision awaiting continuation.
- Keep saved drafts, published versions, and test runs identifiable through their existing labels and IDs.
- Keep fonts, graphics, and application assets local.

### Custom logic and pinned calls

Use the Custom logic glyph in the step library, canvas and authorized receipt
inspector. Place authoring in a wide dialog so a rule can be edited without
compressing the workflow canvas. Use native labeled controls for exact types,
null and absent values. Field, program, example, reference, version and
assistance panels share the existing dialog, tab, field and button treatments.

Present a decision row as a labeled disclosure with its condition and named
output formulas. Keep Otherwise visible as a distinct outcome. Render formula
changes and version comparisons in local scrolling tables. On narrow screens,
stack the field and outcome columns while keeping the controls visible. Place
revision, digest, evaluator and coverage near their corresponding rule or test
result. Show clause evidence only in a permitted receipt or example view.

Subworkflow and local extension steps use the normal execution connector and
input mappings. Show the child release or extension digest with the call.
Distinguish pure local calculation from a synthetic ledger write in both
configuration and evidence.
