# Independent review of the post-restart Chrome evidence

11 November 2026. I checked the [post-restart observations](CHROME_ACCEPTANCE.md)
against the [pre-restart evidence](../CHROME_ACCEPTANCE.md) and the pilot acceptance
checklist. The lead performed the Chrome interactions. The task owner confirmed
that the listener on `127.0.0.1:8808` changed processes after the user restarted
the same disposable workspace. I independently checked all seven corrected source
and build files against their [recorded SHA-256 hashes](../corrected-build-sha256.json).

| Acceptance check | Evidence reviewed |
| --- | --- |
| Same-database restart | Both service cases retained their run and packet IDs, pending status and absent results. The urgent packet also retained its exact fields, digest and three source receipt IDs. |
| Expired review | The same blocked run retained its expired packet, digest and three receipt IDs. Corrected Chrome history pointed to the retained proposal and evidence. No result was saved. |
| Exact approval | Both displayed service fields matched literally. The verified review receipt linked the recorded decision and original packet digest. The verified saved-result receipt identified both source fields. |
| Rejection | Keyboard activation recorded the decision. The original routine run ended rejected without a result and exposed the matching review receipt. |
| Observer permissions | The observer opened a verified receipt and run history. Chrome disabled authoring, submission and decision controls. Disabled Save and Queue attempts left the history count unchanged. |
| Reviewer interaction | At 390 × 844, the proposal and decision controls were visible with vertical scrolling. Tab and Enter operated the decision controls. An offline refresh preserved the reason and disabled decisions until a successful refresh. |
| Supplier reuse | One live approval on the imported supplier workflow preserved all six displayed fields, including nested JSON and the exact decimal strings, with verified decision and saved-result receipts. |

The two Chrome reports contain no fixture access codes. The manual evidence
supports the core synthetic service workflow and one supplier approval. Fresh
automated axe, numeric overflow, network and page-error instrumentation, and
lost-acknowledgement replay remain open. The observer check covers the browser
controls. The supplier check covers the Studio workflow for `SUP-01`. The live
SDK consumer and the other supplier scenarios were outside this rehearsal.
