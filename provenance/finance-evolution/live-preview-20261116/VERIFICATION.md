# Live preview smoke check — November 16, 2026

After the user explicitly authorized starting the preview, bootstrap and foreground launch succeeded in the normal execution environment. No security changes or escalation were used. The earlier loopback blocker did not reproduce on this attempt.

- Packaged source: `build/finance-evolution-20261116-r2/project`, copied intact into `build/finance-preview-20261116-vh860m7m/project`.
- Offline bootstrap installed Desk 0.2.0 and SDK/runtime 0.8.1 into sibling `environment/`, with fresh sibling `workspace/`.
- Command from the copied project: `../environment/bin/python launch.py --workspace ../workspace --studio-port 8843 --desk-port 8844`.
- Managed foreground execution session: `82052`. Studio child PID 19878, Desk child PID 19883 at verification. Both listen only on 127.0.0.1.
- Launcher observed both owned startup banners and successful HTTP readiness before printing URLs.
- In-app browser loaded Desk, signed in using the process-scoped synthetic author code, displayed active release version 1 and all four ACRs with the confirmed-input panel. Screenshot: `desk-preview.jpg`.
- In-app browser loaded `http://127.0.0.1:8843/#/workflows/finance-acr-review` and displayed the five-step Finance graph with four connections and typed inputs.
- Both preview tabs retained as deliverables. No workflow edits, submissions, decisions or local handoffs were made during this smoke check. Fixture codes were not saved into project files or evidence.

The preview is intentionally left running for the user's explicitly authorized use. Stop both children normally by sending Ctrl-C to managed session 82052, then verify ports 8843/8844 are closed. No detached service or OS persistence was created. Previous services, databases and ports 8820/8822 were left untouched.

This qualifies actual startup, loopback readiness, page loading, synthetic sign-in and queue/workflow rendering on the observed in-app browser viewport. It does not qualify the full automated Chrome acceptance suite, end-to-end live approval/recovery, axe, keyboard/focus/overflow behavior, desktop/laptop/narrow coverage or human usability. Those criteria remain open.
