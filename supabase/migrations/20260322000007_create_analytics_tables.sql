-- =============================================================================
-- Migration: 20260322000007_create_analytics_tables.sql
-- Description: Analytics aggregates, audit logs, AI cost tracking, job queue
-- Depends on: 20260322000002_create_core_tables.sql
-- =============================================================================

-- ---------------------------------------------------------------------------
-- analytics_daily
-- Pre-computed daily rollups per organization.
-- Written by a nightly background job; read by the analytics dashboard.
-- Never query raw tables for dashboard metrics — read this table instead.
-- ---------------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS analytics_daily (
    id                      UUID        PRIMARY KEY DEFAULT gen_random_uuid(),
    organization_id         UUID        NOT NULL REFERENCES organizations(id) ON DELETE CASCADE,
    date                    DATE        NOT NULL,

    -- Volume
    videos_processed        INT         NOT NULL DEFAULT 0,
    minutes_processed       FLOAT       NOT NULL DEFAULT 0.0,

    -- Decision breakdown
    decisions_approve       INT         NOT NULL DEFAULT 0,
    decisions_flag          INT         NOT NULL DEFAULT 0,
    decisions_restrict      INT         NOT NULL DEFAULT 0,
    decisions_remove        INT         NOT NULL DEFAULT 0,

    -- Auto vs human split
    auto_moderated_count    INT         NOT NULL DEFAULT 0,
    human_reviewed_count    INT         NOT NULL DEFAULT 0,

    -- Per-category flagged video counts
    -- e.g. {"nudity": 12, "violence": 8, "hate_speech": 3}
    category_counts         JSONB       NOT NULL DEFAULT '{}',

    -- Performance
    avg_processing_seconds  FLOAT,

    -- Cost
    ai_cost_usd             FLOAT       NOT NULL DEFAULT 0.0,

    -- Quality signals (populated when moderators override AI decisions)
    false_positive_count    INT         NOT NULL DEFAULT 0,
    false_negative_count    INT         NOT NULL DEFAULT 0,

    created_at              TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at              TIMESTAMPTZ NOT NULL DEFAULT NOW(),

    -- One row per org per calendar date
    CONSTRAINT analytics_daily_org_date_unique UNIQUE (organization_id, date),

    CONSTRAINT analytics_daily_videos_nn            CHECK (videos_processed >= 0),
    CONSTRAINT analytics_daily_minutes_nn           CHECK (minutes_processed >= 0.0),
    CONSTRAINT analytics_daily_cost_nn              CHECK (ai_cost_usd >= 0.0),
    CONSTRAINT analytics_daily_false_positive_nn    CHECK (false_positive_count >= 0),
    CONSTRAINT analytics_daily_false_negative_nn    CHECK (false_negative_count >= 0)
);

COMMENT ON TABLE  analytics_daily                       IS 'Pre-computed daily analytics per org. Updated by nightly rollup job. Direct queries on raw tables should NOT be used for dashboard endpoints.';
COMMENT ON COLUMN analytics_daily.category_counts       IS 'Per-category count of videos flagged that day: {"nudity": 12, "violence": 8}.';
COMMENT ON COLUMN analytics_daily.false_positive_count  IS 'AI auto-approved videos later overridden to restrict/remove by a human moderator.';
COMMENT ON COLUMN analytics_daily.false_negative_count  IS 'AI auto-approved videos later reported as harmful (via appeals / manual review).';

-- updated_at trigger
DO $$ BEGIN
    CREATE TRIGGER analytics_daily_updated_at
        BEFORE UPDATE ON analytics_daily
        FOR EACH ROW EXECUTE FUNCTION set_updated_at();
EXCEPTION WHEN duplicate_object THEN NULL;
END $$;

-- ---------------------------------------------------------------------------
-- audit_logs
-- Append-only log for sensitive and compliance-relevant actions.
-- Covers RBAC changes, policy activations, API key lifecycle, member invites.
-- ---------------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS audit_logs (
    id              UUID        PRIMARY KEY DEFAULT gen_random_uuid(),
    organization_id UUID        NOT NULL REFERENCES organizations(id) ON DELETE CASCADE,

    -- The user who performed the action (null for system/automated actions)
    actor_id        UUID        REFERENCES users(id) ON DELETE SET NULL,

    -- Dot-namespaced action string, e.g. 'policy.activated', 'member.invited',
    -- 'api_key.revoked', 'video.deleted', 'org.settings_changed'
    action          TEXT        NOT NULL,

    -- The type of entity acted upon
    resource_type   TEXT,

    -- UUID of the entity acted upon (nullable for bulk/org-level actions)
    resource_id     UUID,

    -- Additional context (diff, before/after state, request params, etc.)
    details         JSONB       NOT NULL DEFAULT '{}',

    -- Network context for security review
    ip_address      INET,
    user_agent      TEXT,

    -- Immutable — no updated_at
    created_at      TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

COMMENT ON TABLE  audit_logs                IS 'Append-only compliance audit log. Never update or delete rows. Used for SOC2 evidence, incident investigation, and RBAC audits.';
COMMENT ON COLUMN audit_logs.action         IS 'Dot-namespaced action identifier. Format: "<resource>.<verb>" e.g. "policy.activated", "member.role_changed".';
COMMENT ON COLUMN audit_logs.resource_id    IS 'UUID of the primary affected entity. Nullable for bulk actions or org-level changes.';
COMMENT ON COLUMN audit_logs.details        IS 'Freeform JSONB context: before/after state, changed fields, reason, etc. Avoid PII unless strictly necessary.';
COMMENT ON COLUMN audit_logs.ip_address     IS 'IPv4 or IPv6 address of the request origin. Stored as inet for efficient range queries.';

-- ---------------------------------------------------------------------------
-- ai_decision_logs
-- Per-call log for every AI inference request in the pipeline.
-- Cost tracking, latency monitoring, compliance, and debugging.
-- ---------------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS ai_decision_logs (
    id              UUID        PRIMARY KEY DEFAULT gen_random_uuid(),
    organization_id UUID        NOT NULL REFERENCES organizations(id) ON DELETE CASCADE,
    video_id        UUID        NOT NULL REFERENCES videos(id) ON DELETE CASCADE,

    -- Pipeline stage that made this call
    -- values: 'yolo_detection', 'nsfw_classification', 'whisper_transcription',
    --         'toxicity_classification', 'signal_fusion'
    stage           TEXT        NOT NULL,

    -- Model identifier, e.g. 'yolov8n', 'whisper-1', 'claude-haiku-3'
    model           TEXT        NOT NULL,

    -- Token counts (null for non-LLM models like YOLO)
    input_tokens    INT,
    output_tokens   INT,

    -- Monetary cost of this single inference call
    cost_usd        FLOAT       NOT NULL DEFAULT 0.0,

    -- Wall-clock latency from request to response
    latency_ms      INT         NOT NULL,

    success         BOOLEAN     NOT NULL,

    -- Error message if success = false
    error           TEXT,

    -- Model-specific metadata (e.g. frame batch size, detection count, confidence)
    metadata        JSONB,

    -- Immutable
    created_at      TIMESTAMPTZ NOT NULL DEFAULT NOW(),

    CONSTRAINT ai_decision_logs_cost_nn     CHECK (cost_usd >= 0.0),
    CONSTRAINT ai_decision_logs_latency_nn  CHECK (latency_ms >= 0)
);

COMMENT ON TABLE  ai_decision_logs              IS 'Per-inference audit log. Every AI API call writes one row. Used for cost attribution, latency SLAs, and debugging.';
COMMENT ON COLUMN ai_decision_logs.stage        IS 'Pipeline stage name — allows cost breakdown per stage in analytics_daily.';
COMMENT ON COLUMN ai_decision_logs.cost_usd     IS 'Actual USD cost of this call (computed from token counts and model pricing rates).';
COMMENT ON COLUMN ai_decision_logs.latency_ms   IS 'Wall-clock ms from initiating the call to receiving the final response.';
COMMENT ON COLUMN ai_decision_logs.metadata     IS 'Model-specific extra data: frame count, batch size, detected language, etc.';

-- ---------------------------------------------------------------------------
-- processing_jobs
-- Tracks every async job in the Redis-backed pipeline.
-- One row per job; updated as the worker processes it.
-- ---------------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS processing_jobs (
    id              UUID                PRIMARY KEY DEFAULT gen_random_uuid(),
    organization_id UUID                NOT NULL REFERENCES organizations(id) ON DELETE CASCADE,
    video_id        UUID                NOT NULL REFERENCES videos(id) ON DELETE CASCADE,

    job_type        job_type_enum       NOT NULL,
    status          job_status_enum     NOT NULL DEFAULT 'queued',

    -- Which worker instance is processing this job (e.g. "worker-3" / hostname)
    worker_id       TEXT,

    -- Retry tracking
    attempt         INT                 NOT NULL DEFAULT 1,
    max_attempts    INT                 NOT NULL DEFAULT 3,

    error_message   TEXT,

    -- Timing
    started_at      TIMESTAMPTZ,
    completed_at    TIMESTAMPTZ,

    -- Immutable insertion timestamp; no updated_at (status replaces it)
    created_at      TIMESTAMPTZ         NOT NULL DEFAULT NOW(),

    CONSTRAINT processing_jobs_attempt_positive     CHECK (attempt >= 1),
    CONSTRAINT processing_jobs_max_attempts_positive CHECK (max_attempts >= 1),
    CONSTRAINT processing_jobs_attempt_lte_max      CHECK (attempt <= max_attempts + 1) -- +1: final failure attempt
);

COMMENT ON TABLE  processing_jobs                   IS 'Async job tracker for the Redis pipeline. Worker updates status/started_at/completed_at in place.';
COMMENT ON COLUMN processing_jobs.worker_id         IS 'Hostname or container ID of the worker that claimed this job — for debugging stuck jobs.';
COMMENT ON COLUMN processing_jobs.attempt           IS 'Current attempt number. Job is dead-lettered when attempt > max_attempts.';
COMMENT ON COLUMN processing_jobs.max_attempts      IS 'Configurable per job type — webhook delivery retries more aggressively than frame extraction.';
