"""Submit one quote or inspect an existing run using the public Python SDK."""

import argparse
import json
import sys

from eva_workflow_sdk import Client, StudioRequestError, StudioWaitTimeout


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("origin", help="Explicit HTTP loopback origin, including port")
    actions = parser.add_subparsers(dest="action", required=True)
    submit = actions.add_parser("submit")
    submit.add_argument("release_id")
    submit.add_argument("request_key")
    submit.add_argument("--request-id", default="REQ-001")
    inspect = actions.add_parser("inspect")
    inspect.add_argument("run_id")
    args = parser.parse_args()

    try:
        with Client.loopback(args.origin) as studio:
            if args.action == "submit":
                admitted = studio.submit_run(
                    args.release_id, {"request_id": args.request_id}, args.request_key
                )
                run = studio.wait_for_run(admitted.id)
            else:
                run = studio.get_run(args.run_id)
    except StudioWaitTimeout as error:
        print(f"Observation timed out. Inspect run {error.run_id}.", file=sys.stderr)
        return 1
    except StudioRequestError as error:
        if error.outcome == "unknown":
            print(
                "Write outcome unknown. Inspect Studio history and retain the original request key.",
                file=sys.stderr,
            )
        else:
            print(
                f"Studio request failed ({error.code}). Check the loopback address and arguments.",
                file=sys.stderr,
            )
        return 1
    except ValueError:
        print("Check the explicit loopback address and port.", file=sys.stderr)
        return 1
    print(json.dumps({"id": run.id, "status": run.status}))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
