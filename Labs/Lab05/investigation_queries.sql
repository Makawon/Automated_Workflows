-- Keep the question, parameters, expected columns, empty-result interpretation and next check.
-- 1. Which expected members have never reached an application attempt?
-- Write your query here.
query(MANIFEST, 'SELECT member_id, planned_request_id FROM batch_members WHERE request_id IS NULL ORDER BY member_id')

-- 2. Which request failed or stopped and later produced a verified result?
-- Write your query here.
SELECT
    earlier.request_id,
    earlier.attempt_id AS failed_or_stopped_attempt_id,
    later.attempt_id   AS verified_attempt_id,
    earlier.status     AS earlier_status,
    later.status       AS later_status,
    earlier.started_at AS earlier_started_at,
    later.started_at   AS later_started_at,
    po.artifact_id     AS produced_artifact_id
FROM processing_attempts AS earlier
JOIN processing_attempts AS later
    ON later.request_id = earlier.request_id
   AND later.attempt_id <> earlier.attempt_id
JOIN processing_outputs AS po
    ON po.attempt_id = later.attempt_id
WHERE LOWER(earlier.status) IN ('failed', 'interrupted', 'stopped', 'cancelled', 'aborted')
  AND LOWER(later.status) IN ('succeeded', 'verified')
  AND (
      later.started_at > earlier.started_at
      OR (later.started_at = earlier.started_at AND later.attempt_id > earlier.attempt_id)
  );

-- 3. Which succeeded products have no location recorded as available?
-- Write your query here. Explain why this does not establish present filesystem state.
SELECT
    pa.artifact_id,
    pa.request_id,
    pa.attempt_id,
    pa.status
FROM processing_artifacts AS pa
WHERE LOWER(pa.status) IN ('succeeded', 'available', 'ready')
  AND NOT EXISTS (
      SELECT 1
      FROM processing_artifact_locations AS pal
      WHERE pal.artifact_id = pa.artifact_id
        AND LOWER(COALESCE(pal.status, pal.state, 'available')) IN ('available', 'present', 'active')
        AND pal.location IS NOT NULL
  );

---Catalogue rows reflect recorded metadata, not live disk I/O: processing_artifact_locations only records what the database was told about an artifact's location and availability state—it does not stat files, check permissions, or verify mount points on the actual filesystem.

---Stale or out-of-band changes can diverge from the database: A file can be deleted, moved, corrupted, or unmounted outside the pipeline (leaving a stale 'available' row in the catalogue), or conversely placed on disk/object storage without a matching 'available' location row ever being inserted.

---Transient or unmounted storage: A product may live on ephemeral scratch space, an unmounted volume, or remote object storage that is reachable or unreachable independently of the recorded status column. Confirming live filesystem state requires an explicit filesystem existence/checksum check (os.path.exists, stat, or storage API probe).

-- 4. Which members rely on old observations?
-- Write your query here. Bind :before and :batch_id; explain the timestamps used.
SELECT
    bm.batch_id,
    bm.member_id,
    bo.observation_id,
    bo.scene_id,
    s.acquired_at   AS scene_acquired_at,
    s.observed_at   AS scene_observed_at,
    bo.created_at   AS observation_linked_at
FROM batch_members AS bm
JOIN batch_observations AS bo
    ON bo.batch_id = bm.batch_id
   AND bo.member_id = bm.member_id
LEFT JOIN scenes AS s
    ON s.scene_id = bo.scene_id
WHERE bm.batch_id = :batch_id
  AND COALESCE(s.acquired_at, s.observed_at, bo.created_at) < :before;