"""The same pricing-request review agent, written with the proposed SDK.

Proposed interface. The SDK is not built, so this file cannot run today.
"""

from ecolab_force_sdk import sources, workflow
from pydantic import BaseModel


class Line(BaseModel):
    item: str
    price: str
    currency: str


class LineFacts(BaseModel):
    agreement_id: str
    lines: list[Line]


sap = sources("sap-vistex")


@workflow(
    id="finance.acr-review",
    owner="commercial-finance-coe",
    data_class="internal-financial",
    reads=[sap.get_acr, sap.open_price_change],
    prompts=["acr-extract", "acr-summary", "acr-return"],
    rules="coe-guidelines",
    approvers="coe-specialist",
    tests="cases/acr-answer-key.csv",
    pass_mark=0.95,
)
def review(run, acr_id: str):
    acr = run.read(sap.get_acr, acr_id)
    opa = run.read(sap.open_price_change, acr)
    facts = run.extract("acr-extract", acr, output=LineFacts)
    findings = run.decide("coe-guidelines", acr, opa, facts)
    summary = run.draft("acr-summary", findings)
    decision = run.approve(acr, findings, summary)
    if decision.approved:
        return run.finish(findings)
    return run.finish(run.draft("acr-return", findings))


# Not in this file, because the SDK and the trusted services provide it:
#   state, checkpoints, restart and the reviewer pause;
#   the calls to SAP and to the model, with their tokens;
#   the records of evidence, findings, drafts and the decision;
#   the reviewer screen, and the check that the decision is for this exact packet;
#   tracing and cost records.
# Still to be written for this use case: the three prompts, the rule pack,
# the answer key and the SAP read contract.
