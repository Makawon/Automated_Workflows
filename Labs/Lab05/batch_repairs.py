"""These functions run, but their decisions need repair. Read SCHEMA_CONTRACT.md."""

def classify_member(context):
    """Classify one expected member from current execution and catalogue evidence."""
    # An active execution needs reconciliation even if an older result exists.
    if context.get("active_attempt"):
        return {"state": "unresolved", "reason": "Execution is still recorded as active"}

    # A verified output remains usable if its original inputs have since moved.
    if context.get("verified_result"):
        return {"state": "complete", "reason": "Output verified"}

    validation_error = (
        context.get("validation_error")
        or context.get("validation_failed", False)
        or context.get("validation_failure")
        or context.get("validation_errors")
    )
    if validation_error:
        return {"state": "failed", "reason": "Validation evidence needs investigation"}

    last_attempt = context.get("last_attempt") or {}
    if not isinstance(last_attempt, dict):
        last_attempt = {}
    last_status = last_attempt.get("status") or context.get(
        "last_attempt_status",
        context.get("attempt_status", context.get("latest_attempt_status")),
    )
    if isinstance(last_status, str):
        last_status = last_status.lower()

    # A normal application failure is not an automatic retry opportunity.
    if last_status in {"failed", "error", "failure"} or context.get("last_attempt_failed", False):
        return {"state": "failed", "reason": "Previous application attempt failed; investigation is required"}

    if context.get("missing_inputs"):
        return {"state": "blocked", "reason": "Required input bytes are unavailable"}

    # attempts_used is the adapter's catalogue-wide count of non-reused attempts;
    # it must not be reset when a coordinator or batch invocation restarts.
    if context.get("attempts_used", 0) >= context.get("max_attempts", 0):
        return {"state": "failed", "reason": "Attempt budget exhausted"}

    stopped_code = last_attempt.get("error_code") in {
        "PROCESS_STOPPED_BEFORE_PUBLISH",
        "PROCESS_STOPPED",
    }
    stopped_status = last_status in {"stopped", "cancelled", "canceled", "terminated"}
    if stopped_status or (last_status == "interrupted" and stopped_code) or context.get("stopped_attempt", False):
        return {"state": "ready", "reason": "Stopped attempt reconciled; another attempt is permitted"}

    return {"state": "ready", "reason": "Inputs verified and an attempt is permitted"}


def verify_result(member, evidence):
    """Validate adapter-produced evidence for the exact request and output bytes."""
    if not isinstance(member, dict) or not isinstance(evidence, dict):
        return False

    request_id = member.get("request_id")
    if not isinstance(request_id, str) or not request_id.strip():
        return False
    if evidence.get("request_id") != request_id:
        return False

    for key in ("attempt_id", "artifact_id"):
        value = evidence.get(key)
        if not isinstance(value, str) or not value.strip():
            return False

    # The adapter records catalogue size and independently measured file size.
    recorded_size = evidence.get("size_bytes", evidence.get("recorded_size_bytes", evidence.get("recorded_size")))
    measured_size = evidence.get("actual_size_bytes", evidence.get("measured_size_bytes", evidence.get("measured_size")))
    if (
        isinstance(recorded_size, bool)
        or isinstance(measured_size, bool)
        or not isinstance(recorded_size, int)
        or not isinstance(measured_size, int)
        or recorded_size <= 0
        or measured_size <= 0
        or recorded_size != measured_size
    ):
        return False

    recorded_hash = evidence.get("sha256", evidence.get("recorded_sha256"))
    measured_hash = evidence.get("actual_sha256", evidence.get("measured_sha256"))
    if not isinstance(recorded_hash, str) or not isinstance(measured_hash, str):
        return False
    if len(recorded_hash) != 64 or len(measured_hash) != 64:
        return False
    try:
        int(recorded_hash, 16)
        int(measured_hash, 16)
    except ValueError:
        return False
    if recorded_hash.lower() != measured_hash.lower():
        return False

    # These are explicit adapter verification results, not inferred defaults.
    return (
        evidence.get("catalogue_link_verified") is True
        and evidence.get("grid_verified") is True
        and evidence.get("provenance_verified") is True
    )


def summarize_batch(rows):
    """Count each expected member once, using its newest observation."""
    states = ("ready", "complete", "blocked", "unresolved", "failed", "unobserved")
    counts = {state: 0 for state in states}
    members = {state: [] for state in states}

    newest = {}
    for row in rows:
        member_id = row["member_id"]
        observation_id = row["observation_id"]
        state = row["state"]
        current = newest.get(member_id)
        if current is None or observation_id > current[0]:
            newest[member_id] = (observation_id, state)

    for member_id in sorted(newest):
        observation_id, state = newest[member_id]
        if observation_id == -1 or state is None:
            state = "unobserved"
        if state not in counts or state == "unobserved":
            if state not in counts:
                raise ValueError(f"Unknown observation state: {state}")
        counts[state] += 1
        members[state].append(member_id)

    return {"expected": len(newest), "counts": counts, "members": members}