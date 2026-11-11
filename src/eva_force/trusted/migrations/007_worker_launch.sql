CREATE TABLE worker_launches(
 launch_id TEXT PRIMARY KEY,
 run_id TEXT NOT NULL REFERENCES runs(id),
 epoch INTEGER NOT NULL CHECK(epoch>0),
 request_json TEXT NOT NULL,
 delivery_status TEXT NOT NULL CHECK(delivery_status IN ('reserved','acknowledged','rejected','outcome_unknown')),
 started INTEGER NOT NULL DEFAULT 0 CHECK(started IN (0,1)),
 UNIQUE(run_id,epoch)
);
INSERT INTO schema_version VALUES(7);
