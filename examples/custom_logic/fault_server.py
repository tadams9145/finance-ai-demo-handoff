"""Inject a post-write acknowledgement loss only in disposable fixture runs."""

from eva_workflow_sdk.cli import main

from studio_lab import logic_extensions
from studio_lab.contracts import Denied

dispatch = logic_extensions.dispatch_synthetic


def lose_acknowledgement(service, team, actor, extension, inputs, key):
    outcome = dispatch(service, team, actor, extension, inputs, key)
    if inputs.get("value", "").startswith("synthetic-ack-loss-"):
        raise Denied("outcome_unknown", "Synthetic acknowledgement loss after local write.", 409)
    return outcome


logic_extensions.dispatch_synthetic = lose_acknowledgement

if __name__ == "__main__":
    main()
