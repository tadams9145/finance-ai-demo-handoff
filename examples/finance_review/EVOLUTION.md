# Rehearse a Finance release upgrade

Use a disposable copy of the packaged seed and its own Desk database. The ACRs,
agreement records and guideline versions here are fictional. The exercise records
local COE dispositions. Springboard and SAP are disconnected.

| Published release | ACR-4101, revision 3, AGR-7101 | Consumer shape |
| --- | --- | --- |
| v1 | Continue. The fictional agreement includes the supporting note. | Three required inputs and eight published fields |
| v2 | Return. The fictional fixture requires a separate revision rationale. | Same inputs and published fields |
| Breaking candidate | Return under the v2 fixture | `guideline_version` is removed from both the review packet and published result |

1. While v1 is active, submit ACR-4101 and leave it awaiting independent review.
   Record the immutable release ID and digest shown on the assessment. Keep the
   packaged `generated/` client as the v1 pin.
2. From the extracted project, publish the checked candidate on the existing
   `finance-acr-review` draft. The command reads one current Studio author
   fixture access code from standard input.

   ```sh
   .venv/bin/python evolve.py --origin http://127.0.0.1:8843
   ```

   Record the printed release ID as `CANDIDATE_RELEASE_ID`. The command
   registers and approves the three new `.v2` operations, saves the revised
   graph with Studio's draft revision check, and explicitly publishes it.
   The approved `.v1` operations stay in the catalog. Use the visual path below
   as an alternative if the session is about authoring the change.
3. Confirm v1 remains active in the Desk immediately after publication. Review
   the fixture difference and generate a candidate against the exact active
   baseline. The command reads one current Studio fixture access code from
   standard input.

   ```sh
   .venv/bin/python prepare.py \
     --origin http://127.0.0.1:8843 \
     --release "$CANDIDATE_RELEASE_ID" \
     --baseline-contract generated/release.contract.json \
     --output generated-v2 \
     --acknowledge-behavior-change
   ```

   The new directory contains the generated Python and TypeScript clients,
   immutable contract and `compatibility.json` with `review_required`.
   Generation leaves the Desk active pointer and prior pin intact. For a
   later upgrade, pass the contract for whichever release is then active.
4. Stop the foreground hosts and restart the launcher against the same
   workspace with `--generated generated-v2 --adopt-release
   --acknowledge-behavior-change`. Reopen the v1 assessment and have a separate
   reviewer decide the original packet. Approving it can save a v1 local
   disposition with `continue`. Create a new assessment of the same fictional ACR
   and check that its v2 packet says `return`. Approving that packet records a
   local request for changes. Verify both records after restarting with the v2 pin.
5. To demonstrate the incompatible candidate, use a disposable workspace
   containing the checked v2 draft and release. Publish the breaking example.

   ```sh
   .venv/bin/python evolve.py --origin http://127.0.0.1:8843 --breaking
   ```

   Give `prepare.py` the printed breaking release ID and the v2 contract as
   its baseline. The generator refuses this release even with acknowledgement
   and leaves the chosen output path unused.

## Make the compatible change in Studio's visual builder

1. In a disposable v1 workspace, stage the same versioned fixtures.

   ```sh
   .venv/bin/python evolve.py --origin http://127.0.0.1:8843 --register-only
   ```

2. Open the existing ACR Finance Review workflow in Studio. From the step
   library, search separately for `finance.acr.lookup.v2`,
   `finance.agreement.facts.v2` and `finance.guidelines.assess.v2` and add them
   to the canvas. Replace the three v1 operation steps in the graph. Keep the
   existing review and Save result steps, and leave the published v1 operations
   approved in the catalog.
3. Set the input mappings on the new steps. Connect lookup to agreement facts,
   agreement facts to assessment, assessment to review, and the review's
   **Approved** exit to Save result. In Save result, change the source of each
   existing field to the corresponding field from the new assessment. In the
   review step, use **Copy saved result fields** and confirm its policy is
   unchanged.

   | Target | Input fields and corresponding source |
   | --- | --- |
   | Lookup | `acr_id`, `revision`, `agreement_id` from workflow input |
   | Agreement facts | Lookup's three identity fields and `source_as_of` |
   | Assessment | Agreement's four fields and `supporting_note` |
   | Save result and review | Assessment's three identity fields, `recommendation`, `guideline_version`, `findings`, `source_as_of`, `synthetic` |

4. Run **Check workflow** and resolve any issues, then **Save draft** and
   **Publish version** as separate actions. On the new release, use
   **Run workflow** with the example inputs and verify the independent review
   shows `return` and `synthetic-acr-guidelines-v2` for ACR-4101. Also exercise
   ACR-4103, revision 4, AGR-7103 and check that stale source stops it before
   review. The hand-edited graph gets new operation step IDs. Use its own
   published release ID in the generation step.

The checked bundles can also be inspected or imported into an empty workspace.
Studio preserves existing workflow IDs during import, so use the authoring
command or visual edit to publish an evolution on the seeded workflow.
Repository tests exercise the standalone commands' helpers through an injected
in-process ASGI transport. The foreground commands are for an environment
where loopback is available.
