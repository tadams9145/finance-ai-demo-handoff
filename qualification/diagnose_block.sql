-- Begin with the run. A withheld result has no row in results.
SELECT run.id AS run_id, run.profile_digest, run.lifecycle, run.business_outcome, run.reason_code,
       receipt.id AS receipt_id, receipt.operation,
       json_extract(receipt.record_json, '$.source_as_of') AS source_as_of,
       receipt.captured_at,
       unixepoch(receipt.captured_at) - unixepoch(json_extract(receipt.record_json, '$.source_as_of'))
           AS age_at_capture_seconds,
       (SELECT count(*) FROM receipts WHERE run_id = run.id) AS retained_receipts,
       (SELECT count(*) FROM results WHERE run_id = run.id) AS published_results
FROM runs AS run
LEFT JOIN receipts AS receipt ON receipt.run_id = run.id
WHERE run.lifecycle = 'blocked';
