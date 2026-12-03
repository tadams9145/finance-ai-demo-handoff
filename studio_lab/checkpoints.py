"""Bounded JSON storage for the installed native LangGraph checkpoint interface.

Only this compiler's sequential scalar channels are supported. No pickle, object
revivers, public checkpoint editing, time travel, or caller-selected thread IDs.
The optional native SQLite distribution is not present in the offline cache.
"""

import json
import re
from collections.abc import Sequence
from typing import TYPE_CHECKING, Any, cast

from langchain_core.runnables import RunnableConfig
from langgraph.checkpoint.base import (
    WRITES_IDX_MAP,
    BaseCheckpointSaver,
    ChannelVersions,
    Checkpoint,
    CheckpointMetadata,
    CheckpointTuple,
)
from langgraph.types import Interrupt

from .contracts import Denied, encoded

if TYPE_CHECKING:
    from .runtime import Studio


class LocalCheckpoints(BaseCheckpointSaver[int]):
    def __init__(self, service: "Studio", team: str, run_id: str, epoch: int):
        super().__init__()
        self.service, self.team, self.run_id, self.epoch = service, team, run_id, epoch

    def _check(self, config: RunnableConfig) -> dict[str, Any]:
        options = config.get("configurable", {})
        if options.get("thread_id") != self.run_id or options.get("checkpoint_ns", "") != "":
            raise Denied("checkpoint_scope", "The checkpoint does not belong to this run.", 403)
        return self.service.assert_worker(self.team, self.run_id, self.epoch)

    def _config(self, checkpoint_id: str) -> RunnableConfig:
        return {
            "configurable": {
                "thread_id": self.run_id,
                "checkpoint_ns": "",
                "checkpoint_id": checkpoint_id,
            }
        }

    def _key(self, checkpoint_id: str) -> str:
        return f"{self.run_id}.{checkpoint_id}"

    def _record(self, checkpoint_id: str, release_digest: str) -> dict[str, Any]:
        record = self.service.get("checkpoint", self._key(checkpoint_id), self.team, required=False)
        if (
            record is None
            or record.get("run_id") != self.run_id
            or record.get("release_digest") != release_digest
            or record.get("checkpoint", {}).get("id") != checkpoint_id
        ):
            raise Denied("checkpoint_integrity", "The checkpoint failed run verification.", 409)
        return record

    def _store(self, kind: str, key: str, body: Any) -> None:
        data = encoded(body)
        if len(data.encode()) > 65536:
            raise Denied("checkpoint_limit", "The local checkpoint limit was exceeded.")
        self.service.db.execute(
            "INSERT INTO documents VALUES(?,?,?,?,?) ON CONFLICT(kind,id,team) DO UPDATE SET body=excluded.body,digest=excluded.digest",
            (kind, key, self.team, data, self.service.row_mac(kind, key, self.team, body)),
        )

    def get_tuple(self, config: RunnableConfig) -> CheckpointTuple | None:
        with self.service.lock:
            run = self._check(config)
            checkpoint_id = config.get("configurable", {}).get("checkpoint_id")
            if not checkpoint_id:
                head = self.service.get("checkpoint_head", self.run_id, self.team, required=False)
                if head is None:
                    prior = self.service.db.execute(
                        "SELECT 1 FROM documents WHERE kind='checkpoint' AND team=? AND id GLOB ? LIMIT 1",
                        (self.team, self._key("*")),
                    ).fetchone()
                    if prior or run["_execution"]["node_attempts"]:
                        raise Denied(
                            "checkpoint_integrity",
                            "The run's saved checkpoint head is missing.",
                            409,
                        )
                    return None
                checkpoint_id = head.get("id")
            if not isinstance(checkpoint_id, str) or not checkpoint_id:
                raise Denied("checkpoint_integrity", "The checkpoint head is invalid.", 409)
            record = self._record(checkpoint_id, run["release_digest"])
            pending = sorted(record["writes"], key=lambda w: (w["path"], w["task"], w["index"]))
            return CheckpointTuple(
                config=self._config(checkpoint_id),
                checkpoint=cast(Checkpoint, record["checkpoint"]),
                metadata=cast(CheckpointMetadata, record["metadata"]),
                parent_config=self._config(record["parent"]) if record["parent"] else None,
                pending_writes=[
                    (
                        w["task"],
                        w["channel"],
                        tuple(Interrupt(id=i["id"], value=i["value"]) for i in w["value"])
                        if w["channel"] == "__interrupt__"
                        else w["value"],
                    )
                    for w in pending
                ],
            )

    def put(
        self,
        config: RunnableConfig,
        checkpoint: Checkpoint,
        metadata: CheckpointMetadata,
        new_versions: ChannelVersions,
    ) -> RunnableConfig:
        with self.service.lock:
            run = self._check(config)
            # JSON round-trip detaches mutable framework values; no serializer hooks.
            clean = json.loads(encoded(checkpoint))
            record = {
                "run_id": self.run_id,
                "release_digest": run["release_digest"],
                "checkpoint": clean,
                "metadata": {
                    k: v for k, v in metadata.items() if k in ("source", "step", "parents")
                },
                "parent": config.get("configurable", {}).get("checkpoint_id"),
                "writes": [],
            }
            with self.service.db:
                self._store("checkpoint", self._key(checkpoint["id"]), record)
                self._store("checkpoint_head", self.run_id, {"id": checkpoint["id"]})
            self.service._boundary("checkpoint_saved", self.run_id)
            return self._config(checkpoint["id"])

    def put_writes(
        self,
        config: RunnableConfig,
        writes: Sequence[tuple[str, Any]],
        task_id: str,
        task_path: str = "",
    ) -> None:
        with self.service.lock:
            run = self._check(config)
            checkpoint_id = config["configurable"]["checkpoint_id"]
            record = self._record(checkpoint_id, run["release_digest"])
            for index, (channel, value) in enumerate(writes):
                # Never persist raw exception text. Controls carry opaque references only.
                if channel == "__error__":
                    continue
                if channel == "__interrupt__":
                    if (
                        not isinstance(value, (list, tuple))
                        or len(value) != 1
                        or not isinstance(value[0], Interrupt)
                        or type(value[0].value) is not dict
                        or set(value[0].value) != {"review_id"}
                        or not re.fullmatch(r"rev_[a-f0-9]{24}", str(value[0].value["review_id"]))
                    ):
                        raise Denied("checkpoint_integrity", "Invalid review pause control.", 409)
                    value = [{"id": value[0].id, "value": value[0].value}]
                if channel == "__resume__":
                    if (
                        not isinstance(value, list)
                        or len(value) != 1
                        or not isinstance(value[0], str)
                        or not re.fullmatch(r"dec_[a-f0-9]{24}", value[0])
                    ):
                        raise Denied(
                            "checkpoint_integrity", "Invalid review continuation control.", 409
                        )
                idx = WRITES_IDX_MAP.get(channel, index)
                if any(w["task"] == task_id and w["index"] == idx for w in record["writes"]):
                    continue
                record["writes"].append(
                    {
                        "task": task_id,
                        "index": idx,
                        "channel": channel,
                        "value": value,
                        "path": task_path,
                    }
                )
            with self.service.db:
                self._store("checkpoint", self._key(checkpoint_id), record)
            for channel, _ in writes:
                if channel == "__interrupt__":
                    self.service._boundary("review_interrupt_saved", self.run_id)
                elif channel == "__resume__":
                    self.service._boundary("review_resume_saved", self.run_id)
