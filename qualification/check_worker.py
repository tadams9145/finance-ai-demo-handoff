"""Import and exercise the worker bundle inside a worker-only locked environment."""

import sys
from collections.abc import Mapping
from importlib.util import find_spec
from pathlib import Path
from typing import Literal


def check(archive: Path) -> None:
    sys.path.insert(0, str(archive.resolve()))
    from pydantic import SecretStr

    from eva_force.contracts.operations import Operation, ReadRequest
    from eva_force.sdk.client import LOGICAL_READ_KEY, TransportResponse
    from eva_force.sdk.worker import WorkerClient
    from eva_force.worker.entry import execute

    assert find_spec("eva_force.trusted") is None
    assert find_spec("eva_force.fixture") is None
    assert find_spec("fastapi") is None

    class Recorder:
        def __init__(self) -> None:
            self.steps: list[str] = []

        def read(self, request: ReadRequest) -> str:
            assert (
                request.operation == Operation.DSR_READ and request.logical_key == LOGICAL_READ_KEY
            )
            self.steps.append("read")
            return "receipt"

        def calculate(self, receipt_ref: str) -> None:
            assert receipt_ref == "receipt"
            self.steps.append("calculate")

        def publish(self) -> None:
            self.steps.append("publish")

    recorder = Recorder()
    execute("archive-check", "dsr", recorder)
    assert recorder.steps == ["read", "calculate", "publish"]

    class Transport:
        def __init__(self) -> None:
            self.paths: list[str] = []

        def request(
            self,
            method: Literal["GET", "POST"],
            path: str,
            *,
            body: Mapping[str, object] | None,
            headers: Mapping[str, str],
        ) -> TransportResponse:
            assert method == "POST" and headers["Authorization"] == "Bearer synthetic-archive-token"
            self.paths.append(path)
            if path.endswith("/read"):
                assert body is not None and body["operation"] == Operation.ACR_READ
                return TransportResponse(200, {"receiptRef": "archive-receipt"})
            if path.endswith("/calculate"):
                assert body == {"receiptRef": "archive-receipt"}
            return TransportResponse(200, {"status": "ok"})

    transport = Transport()
    execute(
        "archive-acr",
        "acr",
        WorkerClient(transport, "archive-acr", SecretStr("synthetic-archive-token")),
    )
    assert transport.paths == [
        f"/private/v1/runs/archive-acr/{action}" for action in ("read", "calculate", "publish")
    ]
    print(
        "Worker archive imported without trusted or FastAPI packages; DSR and private-API ACR requested all three capabilities."
    )


if __name__ == "__main__":
    check(Path(sys.argv[1]))
