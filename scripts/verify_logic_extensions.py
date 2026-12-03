"""Run the real offline Wasm helper outside the subprocess-free Studio unit suite."""

import base64
import json
import subprocess
from copy import deepcopy
from unittest.mock import patch

from studio_lab.contracts import Denied
from studio_lab.logic_extensions import catalog, execute_pure


def main() -> None:
    ext = catalog()[0]
    assert execute_pure(ext, {"left": -417, "right": 221}) == {"total": -196}
    assert execute_pure(ext, {"left": 2147483647, "right": 1}) == {"total": -2147483648}
    signed_div = deepcopy(ext)
    code = base64.b64decode(ext["implementation"]["module_base64"])
    signed_div["implementation"]["module_base64"] = base64.b64encode(
        code[:-2] + bytes([0x6D, 0x0B])
    ).decode()
    assert execute_pure(signed_div, {"left": -9, "right": 2}) == {"total": -4}
    for left, right in [(20, 0), (-2147483648, -1)]:
        try:
            execute_pure(signed_div, {"left": left, "right": right})
        except Denied as error:
            assert error.code == "extension_trap"
        else:
            raise AssertionError("Expected an integer division trap.")
    deadline = deepcopy(ext)
    deadline["limits"]["timeout_ms"] = 1
    handles = []
    popen = subprocess.Popen

    def capture(*args, **kwargs):
        handle = popen(*args, **kwargs)
        handles.append(handle)
        return handle

    with patch("studio_lab.logic_extensions.subprocess.Popen", side_effect=capture):
        try:
            execute_pure(deadline, {"left": 3, "right": 4})
        except Denied as error:
            assert error.code == "extension_deadline"
        else:
            raise AssertionError("Expected the helper startup deadline.")
    assert len(handles) == 1 and handles[0].poll() is not None
    print(
        json.dumps(
            {"profile": "wasm_i32", "actual_process": True, "deadline_reaped": True, "passed": 6}
        )
    )


if __name__ == "__main__":
    main()
