"""Foreground loopback-only static/API server. Stops normally on Ctrl-C."""

import argparse
import mimetypes
import os
import secrets
import tempfile
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import unquote, urlsplit

from fastapi.testclient import TestClient

from .api import create_app
from .runtime import DatabaseInUse, Studio


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--port", type=int, default=8787)
    parser.add_argument("--database", type=Path)
    parser.add_argument(
        "--review-fixtures",
        action="store_true",
        help="Enable synthetic identity access codes and the separate review example.",
    )
    parser.add_argument(
        "--no-worker",
        action="store_true",
        help="Keep submissions queued for a later foreground worker session.",
    )
    parser.add_argument("--ui-directory", type=Path, help="Serve a separate local UI build.")
    args = parser.parse_args()
    if not 1024 <= args.port <= 65535:
        parser.error("Choose a port between 1024 and 65535.")
    os.environ["LANGSMITH_TRACING"] = "false"
    os.environ["LANGCHAIN_TRACING_V2"] = "false"
    dist = (args.ui_directory or Path(__file__).resolve().parents[1] / "studio-ui/dist").resolve()
    if not (dist / "index.html").is_file():
        parser.error("Build studio-ui first: npm --prefix studio-ui run build")
    temporary = tempfile.TemporaryDirectory(prefix="eva-studio-")
    try:
        service = Studio(args.database or Path(temporary.name) / "studio.sqlite")
    except DatabaseInUse as error:
        temporary.cleanup()
        parser.error(str(error))
    access = None
    if args.review_fixtures:
        from .fixtures import review_template

        spec = review_template()
        if service.get("draft", spec.id, "lab", required=False) is None:
            service.save("lab", spec, 0)
        access = {
            secrets.token_urlsafe(24): ("lab", subject)
            for subject in ("author", "reviewer", "observer")
        }
    app = create_app(service, fixture_access=access)

    class Handler(BaseHTTPRequestHandler):
        def log_message(self, _format: str, *args: object) -> None:
            pass

        def handle_request(self) -> None:
            if self.headers.get("Host") not in (f"127.0.0.1:{args.port}", f"localhost:{args.port}"):
                self.send_error(403)
                return
            try:
                length = int(self.headers.get("Content-Length", "0"))
            except ValueError:
                self.send_error(400)
                return
            if length < 0 or length > 65536 or self.headers.get("Transfer-Encoding"):
                self.send_error(413)
                return
            if self.path.startswith("/api/"):
                # A transport per request avoids cross-browser cookie sharing.
                with TestClient(
                    app, base_url=f"http://{self.headers['Host']}", raise_server_exceptions=False
                ) as client:
                    response = client.request(
                        self.command,
                        self.path,
                        content=self.rfile.read(length),
                        headers=dict(self.headers),
                        follow_redirects=False,
                    )
                self.send_response(response.status_code)
                for key, value in response.headers.multi_items():
                    if key.lower() not in ("content-length", "transfer-encoding"):
                        self.send_header(key, value)
                body = response.content
            elif self.command == "GET":
                path = (dist / unquote(urlsplit(self.path).path).lstrip("/")).resolve()
                if not path.is_relative_to(dist):
                    self.send_error(403)
                    return
                if not path.is_file():
                    path = dist / "index.html"
                body = path.read_bytes()
                self.send_response(200)
                self.send_header(
                    "Content-Type", mimetypes.guess_type(path)[0] or "application/octet-stream"
                )
                self.send_header("Cache-Control", "no-store")
                self.send_header(
                    "Content-Security-Policy",
                    "default-src 'self'; script-src 'self'; style-src 'self' 'unsafe-inline'; img-src 'self' data:; font-src 'self'; connect-src 'self'; frame-ancestors 'none'; base-uri 'none'; form-action 'self'",
                )
            else:
                self.send_error(405)
                return
            self.send_header("X-Content-Type-Options", "nosniff")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)

        do_GET = handle_request
        do_POST = handle_request
        do_PUT = handle_request

    server = ThreadingHTTPServer(("127.0.0.1", args.port), Handler)
    server.daemon_threads = True
    stop_worker = threading.Event()

    def work() -> None:
        while not stop_worker.is_set():
            try:
                if not service.work_next():
                    stop_worker.wait(0.2)
            except Exception:
                # Do not leak stored payloads or exception details into server logs.
                print(
                    "Local worker stopped after an integrity failure. Inspect the run history.",
                    flush=True,
                )
                return

    worker = threading.Thread(target=work, name="eva-local-worker")
    if not args.no_worker:
        worker.start()
    print(
        f"EVA Studio: http://127.0.0.1:{args.port} · synthetic data only · Ctrl-C to stop",
        flush=True,
    )
    if access:
        for code, (_, subject) in access.items():
            print(f"Synthetic {subject} access code (this process only): {code}", flush=True)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        server.server_close()
        stop_worker.set()
        if worker.is_alive():
            worker.join()
        service.close()
        temporary.cleanup()


if __name__ == "__main__":
    main()
