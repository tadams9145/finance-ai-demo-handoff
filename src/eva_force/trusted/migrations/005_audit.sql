CREATE TABLE audit_events(
 event_id INTEGER PRIMARY KEY REFERENCES events(id),
 audit_json TEXT NOT NULL
);
CREATE TABLE audit_migration(singleton INTEGER PRIMARY KEY CHECK(singleton=1), legacy_event_id INTEGER NOT NULL);
INSERT INTO audit_migration SELECT 1,COALESCE(MAX(id),0) FROM events;
INSERT INTO schema_version VALUES(5);
