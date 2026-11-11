"""Observable guard used by local developer rehearsals, never an OS sandbox."""

import os
import socket
import sys
from typing import Any


def install_guard() -> list[str]:
    os.environ["LANGSMITH_TRACING"] = "false"
    os.environ["LANGCHAIN_TRACING_V2"] = "false"
    socket.has_ipv6 = False
    attempts: list[str] = []

    def audit(event: str, arguments: tuple[Any, ...]) -> None:
        if (
            event == "socket.__new__" and arguments[1] in (socket.AF_INET, socket.AF_INET6)
        ) or event in {
            "socket.connect",
            "socket.bind",
            "socket.sendto",
            "socket.getaddrinfo",
            "socket.gethostbyname",
            "socket.gethostbyaddr",
            "socket.getnameinfo",
            "subprocess.Popen",
            "os.system",
            "os.exec",
            "os.posix_spawn",
            "os.fork",
            "os.forkpty",
        }:
            attempts.append(event)
            raise RuntimeError("Offline rehearsal forbids network and process access.")

    sys.addaudithook(audit)
    return attempts
