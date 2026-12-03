CREATE INDEX audit_identity ON audit_events(
 CASE WHEN json_valid(audit_json) THEN
 coalesce(json_extract(audit_json,'$.audit_id'),json_extract(audit_json,'$.auditId')) END
);
INSERT INTO schema_version VALUES(6);
