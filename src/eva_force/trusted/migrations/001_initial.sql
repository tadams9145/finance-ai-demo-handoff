PRAGMA foreign_keys=ON;
CREATE TABLE IF NOT EXISTS schema_version(version INTEGER PRIMARY KEY);
INSERT OR IGNORE INTO schema_version VALUES(1);
CREATE TABLE IF NOT EXISTS apps(app TEXT PRIMARY KEY, enrolled INTEGER NOT NULL);
CREATE TABLE IF NOT EXISTS grants(app TEXT NOT NULL,user TEXT NOT NULL,scope TEXT NOT NULL,subject TEXT NOT NULL,permission TEXT NOT NULL,PRIMARY KEY(app,user,scope,subject,permission));
CREATE TABLE IF NOT EXISTS runs(
 id TEXT PRIMARY KEY,app TEXT NOT NULL,user TEXT NOT NULL,admission_key TEXT NOT NULL,
 input_digest TEXT NOT NULL,start_json TEXT NOT NULL,profile_digest TEXT NOT NULL,
 lifecycle TEXT NOT NULL,business_outcome TEXT NOT NULL,approval_state TEXT NOT NULL,
 reason_code TEXT,phase TEXT NOT NULL,epoch INTEGER NOT NULL DEFAULT 0,
 attempts INTEGER NOT NULL DEFAULT 0,lease_until TEXT,deadline TEXT NOT NULL,
 created_at TEXT NOT NULL,supersedes_run_id TEXT,
 UNIQUE(app,user,admission_key));
CREATE TABLE IF NOT EXISTS dispatch_intents(run_id TEXT PRIMARY KEY REFERENCES runs(id),state TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS invocations(
 id TEXT PRIMARY KEY,run_id TEXT NOT NULL REFERENCES runs(id),operation TEXT NOT NULL,
 logical_key TEXT NOT NULL,digest TEXT NOT NULL,state TEXT NOT NULL,receipt_id TEXT,
 UNIQUE(run_id,operation,logical_key));
CREATE TABLE IF NOT EXISTS receipts(
 id TEXT PRIMARY KEY,run_id TEXT NOT NULL REFERENCES runs(id),invocation_id TEXT UNIQUE NOT NULL,
 schema_version INTEGER NOT NULL,operation TEXT NOT NULL,profile_digest TEXT NOT NULL,
 parameter_digest TEXT NOT NULL,content_digest TEXT NOT NULL,record_json TEXT NOT NULL,
 captured_at TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS candidates(run_id TEXT PRIMARY KEY REFERENCES runs(id),result_json TEXT NOT NULL,receipt_id TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS results(run_id TEXT PRIMARY KEY REFERENCES runs(id),schema_version INTEGER NOT NULL,result_json TEXT NOT NULL,receipt_id TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS events(id INTEGER PRIMARY KEY AUTOINCREMENT,run_id TEXT NOT NULL REFERENCES runs(id),code TEXT NOT NULL,at TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS review_packets(run_id TEXT NOT NULL REFERENCES runs(id),version INTEGER NOT NULL,digest TEXT NOT NULL,packet_json TEXT NOT NULL,expires_at TEXT NOT NULL,state TEXT NOT NULL,PRIMARY KEY(run_id,version));
CREATE TABLE IF NOT EXISTS decisions(id TEXT PRIMARY KEY,run_id TEXT NOT NULL REFERENCES runs(id),version INTEGER NOT NULL,reviewer TEXT NOT NULL,decision_key TEXT NOT NULL,digest TEXT NOT NULL,body_json TEXT NOT NULL,at TEXT NOT NULL,UNIQUE(run_id,reviewer,decision_key),UNIQUE(run_id,version));
