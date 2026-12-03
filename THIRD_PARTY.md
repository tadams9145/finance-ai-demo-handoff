# UI source and dependency provenance

React Flow is installed as `@xyflow/react`. React, Radix UI, Lucide, Tailwind and the other dependencies are pinned in `studio-ui/package-lock.json`. Their notices remain in the installed packages; Vite also preserves applicable license banners in its built output. The application loads these assets locally.

The Button, Input, Textarea, Badge, Select, Tabs and Dialog components were obtained from the official shadcn/ui New York registry during the authorized dependency setup:

`https://ui.shadcn.com/r/styles/new-york/{component}.json`

Original registry responses are retained in `provenance/shadcn/`. Local adaptations remove client-only framework directives, apply consistent formatting, give Badge its style hook, and make Textarea resizing consistent. Application-level styling, labels and dialog focus behavior are maintained separately. The shadcn MIT license is retained at `provenance/shadcn/LICENSE`; it was verified from the npm `shadcn@4.23.0` package, whose archive and integrity metadata are retained alongside it.

Prettier, TypeScript, Vite, Playwright, axe-core and `@google/design.md` are development dependencies. Browser checks use an existing local Chromium executable and never install a browser automatically. The original Python dependencies and lockfile are preserved without modification.
