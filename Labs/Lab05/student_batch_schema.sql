-- Write all three table definitions using SCHEMA_CONTRACT.md.
-- The completed support/ schemas describe previous labs only.

CREATE TABLE IF NOT EXISTS batches (
    batch_id TEXT NOT NULL PRIMARY KEY,
    manifest_json TEXT NOT NULL,
    created_at TEXT NOT NULL,
    CONSTRAINT valid_manifest_json CHECK (json_valid(manifest_json))
);

CREATE TABLE IF NOT EXISTS batch_members (
    batch_id TEXT NOT NULL,
    member_id TEXT NOT NULL,
    planned_request_id TEXT NOT NULL,
    request_id TEXT,
    spec_json TEXT NOT NULL,
    PRIMARY KEY (batch_id, member_id),
    UNIQUE (batch_id, planned_request_id),
    FOREIGN KEY (batch_id) REFERENCES batches(batch_id),
    FOREIGN KEY (request_id) REFERENCES processing_requests(request_id),
    CONSTRAINT request_id_is_planned CHECK (request_id IS NULL OR request_id = planned_request_id),
    CONSTRAINT valid_spec_json CHECK (json_valid(spec_json))
);

CREATE TABLE IF NOT EXISTS batch_observations (
    observation_id INTEGER PRIMARY KEY AUTOINCREMENT,
    batch_id TEXT NOT NULL,
    member_id TEXT NOT NULL,
    observed_at TEXT NOT NULL,
    state TEXT NOT NULL,
    reason TEXT NOT NULL,
    attempt_id TEXT,
    evidence_json TEXT NOT NULL,
    FOREIGN KEY (batch_id, member_id) REFERENCES batch_members(batch_id, member_id),
    FOREIGN KEY (attempt_id) REFERENCES processing_attempts(attempt_id),
    CONSTRAINT state_is_valid CHECK (state IN ('ready', 'complete', 'blocked', 'unresolved', 'failed')),
    CONSTRAINT reason_not_empty CHECK (length(trim(reason)) > 0),
    CONSTRAINT valid_evidence_json CHECK (json_valid(evidence_json))
);

CREATE INDEX IF NOT EXISTS idx_batch_observations_member_history
    ON batch_observations(batch_id, member_id, observation_id);