# Finance Review Desk frontend

The React frontend is the local analyst and COE reviewer interface for the synthetic Finance Desk. It uses the same-origin `/desk` API and serves compiled assets with the packaged backend. Start the desk using the host instructions in the parent project. Obtain fixture access codes from the host bootstrap output and enter one in the desk. Codes are held only in the active form and cleared after submission. The browser stores neither credentials nor access codes.

## Rehearse the desk

1. Sign in as an analyst and open an ACR. Check its ID, revision and agreement before confirming **Request assessment**.
2. Use **Refresh assessment** to reopen a run and its review packet. Load verified receipts under **Source evidence**. Execution diagnostics and the saved event feed have their own disclosures.
3. Switch to a different fixture identity with COE review permission. Open the packet under **COE review**, enter a reason, then approve the exact recommendation or reject the assessment. Approving a return asks for changes. Rejecting ends the run without a disposition.
4. After an approved run completes, select **Save local disposition**. Reopen the record in **Saved dispositions** to see the exact result and its publication receipt. Springboard and SAP are disconnected.
5. After a restart, sign in again and reopen the saved assessment from the queue or its link. An unknown acknowledgement can be replayed with the original inputs and key. Reassessment is a new linked request. Event reconnect continues from the saved checkpoint. An expired checkpoint requires **Reconcile events**.

Search filters and unsent review drafts stay in memory while navigating as the same identity. An identity change clears the workspace. Confirmed intents and review decisions are recovered through the desk API. The UI uses UTC and its own local stylesheet derived from the EVA design tokens so the packaged app has no Studio UI runtime dependency. Radix owns modal focus containment. The desk uses native lists, buttons, links, text fields and disclosures.

## Local checks

Run the package's `typecheck` and `build` scripts with the provisioned local dependencies. The production build belongs in an isolated output directory. Presentation and static component tests can be bundled with the local esbuild binary and run with Node's test runner.

```sh
check_dir=$(mktemp -d)
./node_modules/.bin/esbuild src/*.test.ts* --bundle --platform=node --format=cjs --jsx=automatic --outdir="$check_dir" --out-extension:.js=.cjs
node --test "$check_dir"/*.test.cjs
```
