# What is simulated in the pricing review

| What the audience sees | What supplies it |
| --- | --- |
| Pricing requests, agreements, change lines, amounts and cited documents | Synthetic fixtures. Each new request gets a new identifier and source timestamp. The price thresholds and approval level are fictional demo policy. |
| AI draft | A scripted adapter returns deterministic text from the synthetic request and agreement identifiers. No model provider receives a request. The rules calculate the route. The reviewer decides. |
| SAP source and downstream status | Cited text and local fixture records stand in for source systems. Approval saves an assessment in the Studio. It sends nothing to SAP or another system of record. |
| Local identities | Short-lived fixture access codes select five role identities on loopback. The release author and activator are distinct, as are the requester and reviewer. The SDK rehearsal supplies a test reviewer. |
| Hosted sandbox design | One Container Apps replica with an in-process worker and local SQLite. The app reseeds synthetic parts at startup. Replacing or restarting the container resets demo state. Hosted verification is recorded separately in the build report. |

The SDK quickstart runs Studio in-process on the local machine. The exported worker calls the local Studio on loopback. The worker reads the result that the Studio approved. The recorded rehearsal drives the analyst and developer roles in scripted sessions operated by the build team. Ease of use by an unaided customer has not been measured.

The Studio records decisions in its own store. An external trust service, a real model and live source integrations are outside this demo. The local tests and rehearsal do not constitute a customer security review or approval.
