-- =============================================================================
-- Migration: 20260322000006_create_integration_tables.sql
-- Description: API key management and webhook infrastructure
-- Depends on: 20260322000002_create_core_tables.sql
-- =============================================================================

-- ---------------------------------------------------------------------------
-- api_keys
-- API keys issued to external platforms for REST API access.
-- Only the hash is stored — the plaintext key is shown once at creation.
-- ---------------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS api_keys (
    id                      UUID                    PRIMARY KEY DEFAULT gen_random_uuid(),
    organization_id         UUID                    NOT NULL REFERENCES organizations(id) ON DELETE CASCADE,
    name                    TEXT                    NOT NULL,

    -- Argon2/bcrypt hash of the full API key — never store plaintext
    key_hash                TEXT                    NOT NULL UNIQUE,

    -- First 8 chars of the key shown in the UI for identification (e.g. "vs_live_")
    key_prefix              TEXT                    NOT NULL,

    -- Per-minute rate limit enforced at the API gateway / FastAPI middleware
    rate_limit_per_minute   INT                     NOT NULL DEFAULT 100,

    -- CORS origins allowed to use this key (null = no origin restriction)
    allowed_origins         TEXT[],

    status                  api_key_status_enum     NOT NULL DEFAULT 'active',

    -- Null = never expires
    expires_at              TIMESTAMPTZ,

    -- Tracking
    last_used_at            TIMESTAMPTZ,
    total_requests          BIGINT                  NOT NULL DEFAULT 0,

    created_at              TIMESTAMPTZ             NOT NULL DEFAULT NOW(),
    updated_at              TIMESTAMPTZ             NOT NULL DEFAULT NOW(),

    CONSTRAINT api_keys_rate_limit_positive     CHECK (rate_limit_per_minute > 0),
    CONSTRAINT api_keys_total_requests_nn       CHECK (total_requests >= 0)
);

COMMENT ON TABLE  api_keys                          IS 'API credentials for external platform access. Plaintext key shown once; only hash persisted.';
COMMENT ON COLUMN api_keys.key_hash                 IS 'Argon2id hash of the full key. Compared on every inbound request.';
COMMENT ON COLUMN api_keys.key_prefix               IS 'Non-secret identifier shown in the management UI (e.g. "vs_live_a1b2c3d4").';
COMMENT ON COLUMN api_keys.rate_limit_per_minute    IS 'Requests-per-minute cap enforced in Redis sliding window counter.';
COMMENT ON COLUMN api_keys.allowed_origins          IS 'If set, requests from other Origins are rejected at the middleware layer.';
COMMENT ON COLUMN api_keys.total_requests           IS 'Lifetime request counter — incremented asynchronously (best-effort).';

-- updated_at trigger
DO $$ BEGIN
    CREATE TRIGGER api_keys_updated_at
        BEFORE UPDATE ON api_keys
        FOR EACH ROW EXECUTE FUNCTION set_updated_at();
EXCEPTION WHEN duplicate_object THEN NULL;
END $$;

-- ---------------------------------------------------------------------------
-- webhook_endpoints
-- Registered URLs to receive async moderation results.
-- ---------------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS webhook_endpoints (
    id                  UUID                    PRIMARY KEY DEFAULT gen_random_uuid(),
    organization_id     UUID                    NOT NULL REFERENCES organizations(id) ON DELETE CASCADE,
    url                 TEXT                    NOT NULL,

    -- HMAC-SHA256 signing secret — included in X-VidSafe-Signature header
    secret              TEXT                    NOT NULL,

    -- Event types this endpoint subscribes to
    -- e.g. ["video.decided", "video.failed", "review.claimed"]
    events              TEXT[]                  NOT NULL DEFAULT '{}',

    status              webhook_status_enum     NOT NULL DEFAULT 'active',

    -- Consecutive delivery failure count; auto-pauses endpoint at threshold
    failure_count       INT                     NOT NULL DEFAULT 0,

    last_delivery_at    TIMESTAMPTZ,

    created_at          TIMESTAMPTZ             NOT NULL DEFAULT NOW(),
    updated_at          TIMESTAMPTZ             NOT NULL DEFAULT NOW(),

    CONSTRAINT webhook_failure_count_nn CHECK (failure_count >= 0)
);

COMMENT ON TABLE  webhook_endpoints                 IS 'Registered callback URLs. VidSafe POSTs signed JSON payloads to these URLs on moderation events.';
COMMENT ON COLUMN webhook_endpoints.secret          IS 'HMAC-SHA256 key. Never returned in API responses after creation; used to sign outbound payloads.';
COMMENT ON COLUMN webhook_endpoints.events          IS 'Event subscription list. Empty array = subscribes to nothing (endpoint inactive in practice).';
COMMENT ON COLUMN webhook_endpoints.failure_count   IS 'Incremented on delivery failure; endpoint auto-transitions to "failed" at 10 consecutive failures.';

-- updated_at trigger
DO $$ BEGIN
    CREATE TRIGGER webhook_endpoints_updated_at
        BEFORE UPDATE ON webhook_endpoints
        FOR EACH ROW EXECUTE FUNCTION set_updated_at();
EXCEPTION WHEN duplicate_object THEN NULL;
END $$;

-- ---------------------------------------------------------------------------
-- webhook_deliveries
-- Delivery attempt log for every webhook event fired.
-- Append-only; used for retry logic and debugging.
-- ---------------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS webhook_deliveries (
    id                  UUID        PRIMARY KEY DEFAULT gen_random_uuid(),
    organization_id     UUID        NOT NULL REFERENCES organizations(id) ON DELETE CASCADE,
    webhook_id          UUID        NOT NULL REFERENCES webhook_endpoints(id) ON DELETE CASCADE,

    -- The video that triggered this event (nullable for org-level events)
    video_id            UUID        REFERENCES videos(id) ON DELETE SET NULL,

    -- Event type string, e.g. "video.decided"
    event               TEXT        NOT NULL,

    -- Full JSON payload sent in the POST body
    payload             JSONB       NOT NULL,

    -- HTTP response from the receiving server
    response_status     INT,
    response_body       TEXT,

    -- Delivery attempt number (1 = first try, 2+ = retries)
    attempt             INT         NOT NULL DEFAULT 1,
    success             BOOLEAN     NOT NULL,

    -- Timestamp of this specific attempt
    delivered_at        TIMESTAMPTZ NOT NULL DEFAULT NOW(),

    -- Immutable — no updated_at
    created_at          TIMESTAMPTZ NOT NULL DEFAULT NOW(),

    CONSTRAINT webhook_deliveries_attempt_positive CHECK (attempt >= 1)
);

COMMENT ON TABLE  webhook_deliveries                    IS 'Immutable log of every webhook delivery attempt. Used for retry scheduling and customer debugging.';
COMMENT ON COLUMN webhook_deliveries.attempt            IS 'Attempt number within the retry sequence. Retry schedule: 1m, 5m, 30m, 2h, 8h.';
COMMENT ON COLUMN webhook_deliveries.response_status    IS 'HTTP status code returned by the receiving server. NULL if the request timed out or failed to connect.';
COMMENT ON COLUMN webhook_deliveries.payload            IS 'Snapshot of the payload sent — immutable record independent of any future schema changes.';
