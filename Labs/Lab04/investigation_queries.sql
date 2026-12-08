-- Write and retain your diagnostic queries here. Use the notebook questions.
-- Enable enforcement when opening your own SQLite session:
PRAGMA foreign_keys = ON;

-- Q1. List requests with their number of attempts, grouped by outcome.
SELECT DISTINCT
    request_id,
    COUNT(*) OVER (PARTITION BY request_id) AS attempt_count,
    first_value(status) OVER (
        PARTITION BY request_id
        ORDER BY started_at DESC
    ) AS latest_status
FROM processing_attempts
ORDER BY request_id;

-- Q2. Starting from an NDVI artifact ID, find its successful producing attempt,
-- normalized request, each input role, original Lab 3 subset, scene, band and AOI.
SELECT
	first_value(po.attempt_id) OVER (
		PARTITION BY pa.attempt_id
		ORDER BY pa.started_at
	) AS successful_attempt,
	pr.normalized_json AS normalized_request,
	pi.role AS input_role,
	ar.subset_id AS subset,
	a.item_id AS scene,
	a.asset_key AS band,
	sr.aoi_json AS aoi
FROM processing_outputs AS po
JOIN processing_attempts AS pa ON pa.attempt_id = po.attempt_id
JOIN processing_requests AS pr ON pr.request_id = pa.request_id
JOIN processing_inputs AS pi ON pi.request_id = pr.request_id
JOIN processing_artifacts AS par ON par.artifact_id = pi.artifact_id
JOIN artifacts AS ar ON ar.artifact_id = par.source_artifact_id
JOIN subset_requests AS sr ON sr.subset_id = ar.subset_id
JOIN assets AS a ON a.asset_id = sr.asset_id
WHERE po.artifact_id = 'output-c44b6ee39f266cfa2b4512e3add7fdf3a11126834fc4518e0e1b045ec93b9cc1' 
	AND pa.status = 'succeeded';

-- Q3. Find failed/interrupted attempts with stage and error; retain recovery rows.
SELECT
	attempt_id,
	status,
	stage,
	error_code,
	error_message
FROM processing_attempts
where status = 'failed';

SELECT
	artifact_id,
	status
FROM processing_artifact_locations
WHERE artifact_id = 'input-59d7497b6d0acac9cc3d487175e8d2cbd5d8612fbd1a58b9e37d8eb83d7c06e1';

-- Q4. Find succeeded attempts whose returned artifact has no available location.
-- Explain why SQL alone cannot prove current filesystem availability.
SELECT
    pa.attempt_id,
    pa.request_id,
    po.role AS output_role,
    po.artifact_id,
    pa.final_path,
    pa.finished_at
FROM processing_attempts AS pa
JOIN processing_outputs AS po
    ON po.attempt_id = pa.attempt_id
WHERE pa.status = 'succeeded'
  AND NOT EXISTS (
      SELECT 1
      FROM processing_artifact_locations AS pal
      WHERE pal.artifact_id = po.artifact_id
        AND pal.status = 'available'
  )
ORDER BY pa.finished_at DESC, pa.attempt_id, po.role;

--A database row in processing_artifact_locations with status = 'available' is only 
--a recorded snapshot from checked_at. Between checked_at and right now, a file can 
--be deleted, moved, unmounted, permission-locked, or corrupted on disk without SQLite 
--knowing unless Python/the filesystem checks the path again. Conversely, a file could 
--exist on disk even if checked_at is stale or marked 'missing'.

-- Q5. Find running attempts and inspect temp/final path, receipt and output links.
SELECT
    pa.attempt_id,
    pa.request_id,
    pa.stage,
    pa.started_at,
    pa.temp_path,
    pa.final_path,
    pa.log_path,
    pa.receipt_json,
    po.role AS output_role,
    po.artifact_id AS output_artifact_id
FROM processing_attempts AS pa
LEFT JOIN processing_outputs AS po
    ON po.attempt_id = pa.attempt_id
WHERE pa.status = 'running'
ORDER BY pa.started_at ASC, pa.attempt_id, po.role;

-- Q6. Compare original calibration metadata with the reviewed configuration.
SELECT
    pa.attempt_id,
    pa.request_id,
    pa.status,
    pa.stage,
    pa.started_at,
    pa.original_config,
    pa.resolved_config_json,
    CASE
        WHEN json_valid(pa.original_config)
         AND json_type(pa.original_config, '$.calibration') IS NOT NULL
            THEN json_extract(pa.original_config, '$.calibration')
        ELSE NULL
    END AS original_calibration,
    CASE
        WHEN json_type(pa.resolved_config_json, '$.calibration') IS NOT NULL
            THEN json_extract(pa.resolved_config_json, '$.calibration')
        ELSE NULL
    END AS reviewed_calibration,
    CASE
        WHEN json_valid(pa.original_config)
         AND json_extract(pa.original_config, '$.calibration')
             IS json_extract(pa.resolved_config_json, '$.calibration')
            THEN 'unchanged'
        ELSE 'changed_or_unstructured'
    END AS calibration_comparison
FROM processing_attempts AS pa
ORDER BY pa.started_at DESC, pa.attempt_id;