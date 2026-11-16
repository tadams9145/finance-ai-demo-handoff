# Finance workflow demo — ready-to-present path

Use the already-verified SDK/runtime 0.9.0 and Desk 0.3.0 build. No product code,
accepted build or original workspace was changed for this rehearsal. The four
prepared examples were submitted, independently decided using distinct synthetic
fixture identities, and read back over the real local HTTP APIs. These are
preloaded rehearsal examples, not actual Finance decisions or human acceptance.

## Open these two tabs

- [Studio: ACR visual workflow](http://127.0.0.1:8853/#/workflows/finance-acr-business-v1)
- [Finance Desk](http://127.0.0.1:8854/#/business)

Use the current author fixture code from the session/foreground console to sign in
separately to both applications. Use the reviewer code only when demonstrating an
independent decision. Codes are process-local and deliberately not saved here.

## Six-to-eight-minute presentation

1. **Visual workflow — 90 seconds.** In Studio, open **ACR Business Assessment**.
   Use **Fit workflow to canvas**. Explain the five actual nodes: OPA condition,
   in-flight OPA check, cited change evaluation, independent review, and publication
   of the approved proposal. Click the evaluation and review nodes to show their
   bindings. No republishing is needed for this demo.
2. **Complete result — two minutes.** Open ACR-6101 below. Show the structured
   request and source citation; current 100, requested 120, PC1 110 and Preferred 115;
   calculated delta 20; approved route and DEMO-ZCAF-1. Show the local handoff and
   explicitly simulated downstream status, which ends at **posting unknown**.
3. **Business alternatives — two minutes.** Open ACR-6102: requested 105 produces
   a proposed return, independently approved as a business return. Open ACR-6103:
   OPA in flight holds the machine-price comparison and produces a return.
   ACR-6104 shows the distinct result of rejecting an assessment: no disposition.
4. **Optional live execution — two-to-three minutes.** As author in Desk choose
   **New dossier → Load synthetic example → Save source dossier**, confirm, then
   **Request assessment**, confirm. ACR-5101 was deliberately left unused.
   Switch identity to reviewer after the source and request are saved. Enter a
   reason, approve the route and confirm. Switch back to author, refresh, then
   **Save local disposition** and confirm. Open its Studio run to show evidence.

Suggested live reason: “Reviewed the synthetic source citations and price
comparisons; approve this exact local route proposal.”

The prepared source snapshots reach their 30-minute eligibility cutoff at about
**5:44 PM Eastern**. They remain readable history after that; do not present an expired
handoff as current. Loading a fresh example explicitly at demo time supplies a
new current source time. Reading or refreshing a screen does not renew old facts.

## Direct comparison links

| Case | What to show | Studio |
| --- | --- | --- |
| [ACR-6101](http://127.0.0.1:8854/#/business/ACR-6101/asm_cab5371ca04642aaa88983eba388a8f1) | Approved route and simulated downstream | [Run evidence](http://127.0.0.1:8853/#/runs/run_d0411d2678e34da7bfa6a34b) |
| [ACR-6102](http://127.0.0.1:8854/#/business/ACR-6102/asm_9ce360eb0c84414cb4041600e1677d89) | Approved business return: below references | [Run evidence](http://127.0.0.1:8853/#/runs/run_b2df77f8c1d04162b8d15f76) |
| [ACR-6103](http://127.0.0.1:8854/#/business/ACR-6103/asm_2268064767774130af4e987c37778839) | OPA in-flight branch: approved return | [Run evidence](http://127.0.0.1:8853/#/runs/run_2206d3ee5c8b431b855ae331) |
| [ACR-6104](http://127.0.0.1:8854/#/business/ACR-6104/asm_1950220e90eb44368d31653472b5bf7e) | Rejected assessment: no business disposition | [Run evidence](http://127.0.0.1:8853/#/runs/run_0c40a724dcaa48cba6a4ca57) |

## Scope statement to use

“This demonstrates an offline ACR workflow: structured changes and cited evidence,
OPA branching, per-line price comparisons, independent review, and a local route or
return. Business rules and routing are fictional demo configuration. Springboard
status is simulated; draft write-back is unresolved, and final SAP posting remains
Springboard-owned. DSR is a separate workflow.”

Do not claim general document/OCR interpretation, live enterprise connections,
Finance-approved policy, production authentication, or completed browser/accessibility
qualification. The exact packaged assets were HTTP-verified; this session has no
callable browser-control tool and has not visually inspected Chrome.

## Running workspace and recovery

Both hosts are intentionally left in a task-owned foreground session for this demo.
Studio 8853 and Desk 8854 bind only 127.0.0.1. Original user services, including 8085,
are untouched. Demo-only databases are in `build/finance-demo-20261116-r1/workspace`.
No background persistence was installed. Keep the controlling session available.

If the preview stops, first verify the ports are unused. From the repository root:

```sh
build/finance-demo-20261116-r1/env/bin/python build/finance-acr-business-20261116-r2/project/launch.py --workspace build/finance-demo-20261116-r1/workspace --workspace-mode business --studio-port 8853 --desk-port 8854
```

This reuses the demo workspace and prints new fixture codes. Do not bootstrap or
reseed it again. Ctrl-C in the controlling session stops both owned hosts. The
managed execution session for the current launcher is 7765; no other process should
be stopped. Historical implementation qualification is in FINANCE_ACR_HANDOFF.md.
