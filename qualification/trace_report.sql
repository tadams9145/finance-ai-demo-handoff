-- The demo creates one synthetic run per database. Follow the saved result's own receipt pointer.
SELECT result.run_id,
       json_extract(result.result_json, '$.amount') AS amount,
       json_extract(result.result_json, '$.currency') AS currency,
       receipt.id AS receipt_id,
       receipt.operation,
       json_extract(receipt.record_json, '$.execution_id') AS fixture_execution_id,
       json_extract(receipt.record_json, '$.effective_identity') AS source_identity,
       json_extract(receipt.record_json, '$.source_as_of') AS source_as_of,
       receipt.captured_at,
       invocation.state AS invocation_state
FROM results AS result
JOIN receipts AS receipt ON receipt.id = result.receipt_id AND receipt.run_id = result.run_id
JOIN invocations AS invocation ON invocation.id = receipt.invocation_id
                             AND invocation.run_id = result.run_id
                             AND invocation.receipt_id = receipt.id;
