"""Seed labeled synthetic rehearsal cases through the running demo's public APIs.

Run with the isolated demo environment. Pass process-local fixture codes as JSON
on stdin; they are never written to the report. The live ACR-5101 example is unused.
"""

import argparse
import copy
import json
import sys
import time
from datetime import UTC, datetime
from pathlib import Path

import httpx
from eva_workflow_sdk import Client, FinanceClient, ReleaseContract


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--project", required=True, type=Path)
    parser.add_argument("--report", required=True, type=Path)
    args = parser.parse_args()
    if args.report.exists():
        parser.error("Use a new report; earlier demo evidence is preserved.")
    codes = json.load(sys.stdin)
    contract = ReleaseContract.load((args.project / "generated/release.contract.json").read_bytes())
    now = datetime.now(UTC).replace(microsecond=0).isoformat()
    base = contract.release.material.spec.example_input["dossier"]
    report = {"prepared_at": now, "synthetic": True, "cases": []}
    with (
        Client.loopback("http://127.0.0.1:8853") as sdk,
        httpx.Client(base_url="http://127.0.0.1:8854", trust_env=False, timeout=10) as author,
        httpx.Client(base_url="http://127.0.0.1:8854", trust_env=False, timeout=10) as reviewer,
    ):
        sdk.sign_in_fixture(codes["author"])
        assert sdk.get_release_contract(contract.release.id).dumps() == contract.dumps()
        finance = FinanceClient(sdk)
        assert finance.cases()["cases"] == [], "Use the fresh, isolated demo workspace."

        def call(browser, method, path, body=None):
            response = browser.request(method, "/desk" + path, json=body)
            if not response.is_success:
                raise RuntimeError(f"{method} {path}: {response.status_code}")
            return response.json()

        for browser, role in ((author, "author"), (reviewer, "reviewer")):
            session = call(browser, "GET", "/session")
            browser.headers["x-desk-csrf"] = session["csrf"]
            session = call(browser, "POST", "/session/identity", {"access_code": codes[role]})
            browser.headers["x-desk-csrf"] = session["csrf"]

        def wait(path, status):
            for _ in range(60):
                result = call(author, "GET", path)
                if result["run"] and result["run"]["status"] == status:
                    return result
                time.sleep(0.2)
            raise RuntimeError(f"Assessment did not reach {status}.")

        for number, label, requested, opa, decision in (
            (6101, "Approved route and simulated downstream", "120.00", "none", "approve"),
            (6102, "Approved business return: below references", "105.00", "none", "approve"),
            (6103, "OPA in-flight branch: approved return", "120.00", "in_flight", "approve"),
            (6104, "Rejected assessment: no business disposition", "120.00", "none", "reject"),
        ):
            dossier = copy.deepcopy(base)
            dossier.update(
                acr_id=f"ACR-{number}", source_as_of=now, effective_on=now[:10], opa_status=opa
            )
            dossier["changes"][0]["requested"] = requested
            header = "|".join(
                str(dossier[k])
                for k in (
                    "acr_id",
                    "revision",
                    "agreement_id",
                    "division",
                    "source_as_of",
                    "effective_on",
                    "opa_status",
                )
            )
            change = dossier["changes"][0]
            line = "|".join(
                str(change[k])
                for k in (
                    "id",
                    "kind",
                    "current",
                    "requested",
                    "pc1",
                    "preferred",
                    "currency",
                    "unit",
                )
            )
            dossier["documents"][0]["text"] = f"ACR|{header}\nCHANGE|{line}"
            source = finance.update_case(
                dossier["acr_id"],
                dossier,
                expected_generation=0,
                request_key=f"demo-{number}-source",
            )
            submitted = call(
                author,
                "POST",
                "/business/assessments",
                {
                    "generation": source["generation"],
                    "dossier": dossier,
                    "request_key": f"demo-{number}-assess",
                },
            )
            path = f"/business/assessments/{submitted['id']}"
            pending = wait(path, "awaiting_review")
            packet = pending["review"]
            call(
                reviewer,
                "POST",
                path + "/decisions",
                {
                    "packet_digest": packet["packet_digest"],
                    "decision": decision,
                    "reason": "Synthetic demo rehearsal: independently checked the exact cited proposal.",
                    "request_key": f"demo-{number}-decision",
                },
            )
            final = wait(path, "completed" if decision == "approve" else "rejected")
            if decision == "approve":
                call(author, "POST", path + "/consume", {"request_key": f"demo-{number}-claim"})
            else:
                assert final["run"]["result"] is None and final["handoff"] is None
            if number == 6101:
                for sequence, status in enumerate(("submitted", "approved", "posting_unknown"), 1):
                    finance.append_event(
                        dossier["acr_id"],
                        {
                            "event_id": f"demo-route-{sequence}",
                            "sequence": sequence,
                            "revision": 1,
                            "status": status,
                            "source_time": now,
                        },
                        request_key=f"demo-route-event-{sequence}",
                    )
            report["cases"].append(
                {
                    "acr_id": dossier["acr_id"],
                    "label": label,
                    "assessment_id": submitted["id"],
                    "run_id": submitted["run_id"],
                    "status": final["run"]["status"],
                    "desk_url": f"http://127.0.0.1:8854/#/business/{dossier['acr_id']}/{submitted['id']}",
                    "studio_url": f"http://127.0.0.1:8853/#/runs/{submitted['run_id']}",
                }
            )
    args.report.write_text(json.dumps(report, indent=2) + "\n")
    print(json.dumps(report, indent=2))


if __name__ == "__main__":
    main()
