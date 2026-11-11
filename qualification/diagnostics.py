"""Exercise a local diagnostic sink on a fresh synthetic DSR or ACR run."""

import argparse
import json
from pathlib import Path
from tempfile import TemporaryDirectory

from pydantic import TypeAdapter

from eva_force.contracts.types import Start
from eva_force.fixture import ANALYST, demo_fixture
from eva_force.trusted.diagnostics import DiagnosticEvent, MemorySink, export_batch


def demonstrate(scenario: str, *, fail_sink: bool = False) -> dict[str, object]:
    class Sink(MemorySink):
        def write(self, event: DiagnosticEvent) -> None:
            if fail_sink:
                raise RuntimeError("SYNTHETIC_SINK_PRIVATE_ERROR")
            super().write(event)

    with TemporaryDirectory() as directory:
        fixture = demo_fixture(Path(directory) / "fixture.sqlite")
        request = (
            json.loads(
                (
                    Path(__file__).resolve().parents[1] / "tests/fixtures/dsr_example.json"
                ).read_text()
            )
            if scenario == "dsr"
            else {
                "workflow": "acr",
                "scope": "DEMO-BUSINESS",
                "period": "2026-10-01",
                "agreementSelection": "A",
                "changeType": "pricing",
            }
        )
        with fixture.public_session(ANALYST) as client:
            admission = client.start(
                TypeAdapter(Start).validate_python(request), "diagnostics-demo"
            )
        assert fixture.run_one_pending()
        sink = Sink()
        result = export_batch(fixture.store, sink)
        with fixture.public_session(ANALYST) as client:
            view = client.status(admission.run_id)
        return {
            "synthetic": True,
            "workflow": scenario,
            "lifecycle": view.lifecycle,
            "approvalState": view.approval_state,
            "sourceReads": len(fixture.source.reads),
            "export": result.model_dump(mode="json", by_alias=True),
            "events": [
                event.model_dump(mode="json", by_alias=True) for event in sink.events.values()
            ],
        }


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("scenario", choices=("dsr", "acr"))
    parser.add_argument("--fail-sink", action="store_true")
    args = parser.parse_args()
    print(json.dumps(demonstrate(args.scenario, fail_sink=args.fail_sink), indent=2))
