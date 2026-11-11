---
version: alpha
name: EVA Studio
description: A compact visual workflow editor with a readable trail from each run to its saved evidence.
colors:
  primary: "#25252a"
  foreground: "#242428"
  background: "#f6f6f8"
  surface: "#ffffff"
  muted: "#5e5e67"
  border: "#e2e2e7"
  input-border: "#909099"
  subtle: "#f0f0f3"
  hover: "#e8e8ed"
  selected: "#ececf1"
  focus: "#4059bd"
  canvas: "#fafafc"
  canvas-dot: "#d3d3dc"
  graph-line: "#85858f"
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
  node: "0.75rem"
spacing:
  control: "0.5rem"
  product-bar: "3.5rem"
  rail: "3.25rem"
  library: "16.25rem"
  inspector: "21rem"
components:
  button:
    backgroundColor: "{colors.primary}"
    textColor: "{colors.surface}"
    rounded: "{rounded.DEFAULT}"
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
    textColor: "{colors.foreground}"
  code-block:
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

Use white panels, a light neutral canvas, charcoal primary actions, and thin gray separators. Reserve blue for visible keyboard focus and small category accents. Data, API, scripted AI, condition, human review, and saved-result nodes use distinct glyphs and small labeled category accents. Use semantic colors with explicit text or icons for outcomes, warnings, and errors.

## Typography

Use the local system sans-serif throughout, with local monospace for code, contracts, and evidence identifiers. Body and control labels are 14px. Use 12px metadata and 24px page headings. The compact product bar uses a 14px workflow name. Use sentence case for controls and headings.

## Layout

A 56px top bar carries EVA Studio, the current workflow context, and primary draft actions. A 52px rail gives persistent access to Builder, Run history, Review inbox, and API & SDK. In Builder the collapsible 260px library and 336px inspector flank the canvas. The canvas has a 20px dot grid, compact controls, and room to pan. The test run section follows the editor in document flow. Long configuration and evidence stay reachable through panel or document scrolling. At smaller widths the inspector moves below the canvas. At phone widths the rail moves above a single-column workspace.

Review inbox uses a packet list and proposal detail. History uses compact run rows and the shared run inspector. API & SDK uses the same form controls, code blocks, and panel spacing. Long identifiers and JSON retain their full values in the detail view.

## Elevation & Depth

Use borders to separate adjoining surfaces. Give nodes, floating controls, and dialogs a low neutral shadow. Avoid blur, gradients, and decorative motion.

## Shapes

Use 8px controls, 12px nodes, and simple one-pixel borders. Use compact badges for status, versions, and categories.

## Components

Button, Input, Textarea, Badge, Select, Tabs, and Dialog are shared primitives. Use accessible names for icon actions, visible keyboard focus, and a clear distinction between active and disabled controls. Preserve entered text through validation and request failures. Keep the keyboard and form alternatives to canvas dragging. Honor reduced motion and keep scrollbars visible.

## Do's and Don'ts

- Mark the workspace as local and synthetic and identify scripted AI output where it appears.
- Show committed run state, including queued work and a decision awaiting continuation.
- Keep saved drafts, published versions, and test runs identifiable through their existing labels and IDs.
- Keep fonts, graphics, and application assets local.
