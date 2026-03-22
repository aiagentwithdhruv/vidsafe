-- =============================================================================
-- Migration: 20260322000004_create_policy_tables.sql
-- Description: Moderation policy configuration and alert settings per org
-- Depends on: 20260322000002_create_core_tables.sql
-- =============================================================================

-- ---------------------------------------------------------------------------
-- moderation_policies
-- Configurable per-organization policies that drive the decision engine.
-- Versioned: every save creates a new row; only one row can be 'active'.
-- ---------------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS moderation_policies (
    id                          UUID                PRIMARY KEY DEFAULT gen_random_uuid(),
    organization_id             UUID                NOT NULL REFERENCES organizations(id) ON DELETE CASCADE,
    name                        TEXT                NOT NULL,

    -- Monotonically increasing version within an org
    version                     INT                 NOT NULL,

    status                      policy_status_enum  NOT NULL DEFAULT 'draft',

    -- Per-category score thresholds, e.g. {"nudity": 0.8, "violence": 0.6, "hate_speech": 0.7}
    thresholds                  JSONB               NOT NULL DEFAULT '{}',

    -- Minimum confidence required for the engine to auto-moderate without human review
    auto_moderate_confidence    FLOAT               NOT NULL DEFAULT 0.95,

    -- Text strings that automatically flag a video regardless of model scores
    keyword_blocklist           TEXT[]              NOT NULL DEFAULT '{}',

    -- Text strings that suppress flagging even when scores exceed thresholds
    keyword_allowlist           TEXT[]              NOT NULL DEFAULT '{}',

    -- Which categories are evaluated by this policy (all others are ignored)
    enabled_categories          TEXT[]              NOT NULL DEFAULT '{}',

    -- Audit
    created_by                  UUID                REFERENCES users(id) ON DELETE SET NULL,
    activated_at                TIMESTAMPTZ,

    created_at                  TIMESTAMPTZ         NOT NULL DEFAULT NOW(),
    updated_at                  TIMESTAMPTZ         NOT NULL DEFAULT NOW(),

    -- Version numbers are unique per org
    CONSTRAINT policies_org_version_unique UNIQUE (organization_id, version),

    CONSTRAINT policies_auto_confidence_range CHECK (auto_moderate_confidence BETWEEN 0.0 AND 1.0),
    CONSTRAINT policies_version_positive      CHECK (version > 0)
);

COMMENT ON TABLE  moderation_policies                       IS 'Versioned per-org moderation configuration. Only one version may be active at a time (enforced by partial unique index below).';
COMMENT ON COLUMN moderation_policies.thresholds            IS 'Score thresholds per category. Videos whose combined_scores exceed a threshold trigger the configured action.';
COMMENT ON COLUMN moderation_policies.auto_moderate_confidence IS 'When fusion confidence >= this value the engine decides automatically; below it the video goes to human review queue.';
COMMENT ON COLUMN moderation_policies.keyword_blocklist     IS 'Any match in transcript auto-flags regardless of model scores.';
COMMENT ON COLUMN moderation_policies.keyword_allowlist     IS 'Any match suppresses flagging for that segment (safe-harbor list).';
COMMENT ON COLUMN moderation_policies.enabled_categories    IS 'Subset of categories to evaluate — allows orgs to opt out of irrelevant signals.';

-- Only one active policy per organization at a time
CREATE UNIQUE INDEX IF NOT EXISTS policies_one_active_per_org
    ON moderation_policies (organization_id)
    WHERE status = 'active';

-- updated_at trigger
DO $$ BEGIN
    CREATE TRIGGER moderation_policies_updated_at
        BEFORE UPDATE ON moderation_policies
        FOR EACH ROW EXECUTE FUNCTION set_updated_at();
EXCEPTION WHEN duplicate_object THEN NULL;
END $$;

-- ---------------------------------------------------------------------------
-- alert_configs
-- Per-organization notification configuration.
-- One row per org — upserted when admin saves alert settings.
-- ---------------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS alert_configs (
    id                          UUID        PRIMARY KEY DEFAULT gen_random_uuid(),
    organization_id             UUID        NOT NULL REFERENCES organizations(id) ON DELETE CASCADE,

    -- Slack incoming webhook URL (optional)
    slack_webhook_url           TEXT,

    -- Email recipients for digest and critical alerts
    email_recipients            TEXT[]      NOT NULL DEFAULT '{}',

    -- Daily digest email toggle
    email_digest_enabled        BOOLEAN     NOT NULL DEFAULT TRUE,

    -- Categories that trigger an immediate (non-digest) alert
    critical_alert_categories   TEXT[]      NOT NULL DEFAULT '{}',

    -- Alert when the pending review queue exceeds this count
    queue_threshold             INT         NOT NULL DEFAULT 100,

    -- Master switch — when false no notifications fire
    enabled                     BOOLEAN     NOT NULL DEFAULT TRUE,

    created_at                  TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at                  TIMESTAMPTZ NOT NULL DEFAULT NOW(),

    -- Exactly one alert config per organization
    CONSTRAINT alert_configs_org_unique UNIQUE (organization_id),
    CONSTRAINT alert_configs_queue_threshold_positive CHECK (queue_threshold > 0)
);

COMMENT ON TABLE  alert_configs                             IS 'Notification settings scoped to an organization. One row per org.';
COMMENT ON COLUMN alert_configs.slack_webhook_url           IS 'Slack incoming webhook URL. If NULL, Slack alerts are skipped.';
COMMENT ON COLUMN alert_configs.critical_alert_categories   IS 'E.g. ["csam", "terrorism"] — categories that bypass digest and fire immediately.';
COMMENT ON COLUMN alert_configs.queue_threshold             IS 'Alert fires when pending review_queue_items count exceeds this value.';

-- updated_at trigger
DO $$ BEGIN
    CREATE TRIGGER alert_configs_updated_at
        BEFORE UPDATE ON alert_configs
        FOR EACH ROW EXECUTE FUNCTION set_updated_at();
EXCEPTION WHEN duplicate_object THEN NULL;
END $$;

-- ---------------------------------------------------------------------------
-- Deferred FK: moderation_decisions -> moderation_policies
-- moderation_decisions is created in migration 00003 before this table exists.
-- The FK is added here once moderation_policies is in place.
-- ---------------------------------------------------------------------------
ALTER TABLE moderation_decisions
    DROP CONSTRAINT IF EXISTS moderation_decisions_policy_id_fkey;

ALTER TABLE moderation_decisions
    ADD CONSTRAINT moderation_decisions_policy_id_fkey
    FOREIGN KEY (policy_id)
    REFERENCES moderation_policies(id)
    ON DELETE SET NULL;
