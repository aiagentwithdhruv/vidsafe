-- =============================================================================
-- Migration: 20260322000002_create_core_tables.sql
-- Description: Core tenant, identity, and video tables
-- Depends on: 20260322000001_create_enums.sql
-- =============================================================================

-- ---------------------------------------------------------------------------
-- organizations
-- One row per customer account. Root of all multi-tenant isolation.
-- ---------------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS organizations (
    id                      UUID            PRIMARY KEY DEFAULT gen_random_uuid(),
    name                    TEXT            NOT NULL,
    slug                    TEXT            NOT NULL UNIQUE,
    plan                    plan_enum       NOT NULL DEFAULT 'starter',

    -- Flexible per-org settings: default thresholds, notification prefs, etc.
    settings                JSONB           NOT NULL DEFAULT '{}',

    -- Usage quota tracking (minutes of video processed per billing cycle)
    monthly_minutes_quota   INT             NOT NULL DEFAULT 100,
    monthly_minutes_used    INT             NOT NULL DEFAULT 0,

    created_at              TIMESTAMPTZ     NOT NULL DEFAULT NOW(),
    updated_at              TIMESTAMPTZ     NOT NULL DEFAULT NOW(),

    CONSTRAINT organizations_minutes_used_non_negative CHECK (monthly_minutes_used >= 0),
    CONSTRAINT organizations_minutes_quota_positive    CHECK (monthly_minutes_quota > 0)
);

COMMENT ON TABLE  organizations                       IS 'Multi-tenant root entity. Every business-data table references this via organization_id.';
COMMENT ON COLUMN organizations.slug                  IS 'URL-safe unique identifier used in subdomains and API paths.';
COMMENT ON COLUMN organizations.settings              IS 'Flexible JSONB bag: default thresholds, digest schedule, timezone, etc.';
COMMENT ON COLUMN organizations.monthly_minutes_quota IS 'Hard cap on video minutes processed in the current billing cycle.';
COMMENT ON COLUMN organizations.monthly_minutes_used  IS 'Running counter; reset to 0 at the start of each billing cycle.';

-- ---------------------------------------------------------------------------
-- users
-- Dashboard identities: moderators, admins, leads, viewers.
-- ---------------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS users (
    id              UUID            PRIMARY KEY DEFAULT gen_random_uuid(),
    organization_id UUID            NOT NULL REFERENCES organizations(id) ON DELETE CASCADE,
    email           TEXT            NOT NULL,
    display_name    TEXT,
    role            user_role_enum  NOT NULL DEFAULT 'viewer',
    avatar_url      TEXT,

    -- Null until first login
    last_login_at   TIMESTAMPTZ,

    created_at      TIMESTAMPTZ     NOT NULL DEFAULT NOW(),
    updated_at      TIMESTAMPTZ     NOT NULL DEFAULT NOW(),

    -- One email address per organization (users can belong to multiple orgs
    -- but each membership has its own row with a distinct email/org pair)
    CONSTRAINT users_email_org_unique UNIQUE (organization_id, email)
);

COMMENT ON TABLE  users                 IS 'Dashboard users scoped to an organization. Auth identity lives in Supabase Auth; this table holds profile + RBAC data.';
COMMENT ON COLUMN users.role            IS 'admin: full access | moderator: review queue + decisions | lead: moderator + policy config | viewer: read-only analytics';
COMMENT ON COLUMN users.last_login_at   IS 'Updated on every successful JWT issue; used for inactive-user cleanup.';

-- ---------------------------------------------------------------------------
-- videos
-- Core submission entity. Every video processed by VidSafe starts here.
-- ---------------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS videos (
    id                          UUID                PRIMARY KEY DEFAULT gen_random_uuid(),
    organization_id             UUID                NOT NULL REFERENCES organizations(id) ON DELETE CASCADE,

    -- Source
    source_type                 video_source_enum   NOT NULL,
    source_url                  TEXT                NOT NULL,  -- original URL or S3 path provided by caller
    s3_key                      TEXT,                          -- VidSafe's own stored copy in S3
    external_id                 TEXT,                          -- caller's video ID for correlation

    -- Pipeline state
    status                      video_status_enum   NOT NULL DEFAULT 'pending',
    priority                    video_priority_enum NOT NULL DEFAULT 'normal',

    -- File metadata (populated after ingestion)
    duration_seconds            FLOAT,
    file_size_bytes             BIGINT,
    mime_type                   TEXT,
    frame_count_extracted       INT,
    frame_rate_analyzed         INT                 NOT NULL DEFAULT 5, -- FPS used for frame extraction

    -- Callback for async result delivery
    callback_url                TEXT,

    -- Arbitrary caller-supplied data (platform IDs, user IDs, content tags, etc.)
    metadata                    JSONB               NOT NULL DEFAULT '{}',

    -- Error details when status = 'failed'
    error_message               TEXT,

    -- Processing timestamps
    processing_started_at       TIMESTAMPTZ,
    processing_completed_at     TIMESTAMPTZ,

    -- Soft delete — never hard-delete videos for audit/compliance reasons
    deleted_at                  TIMESTAMPTZ,

    created_at                  TIMESTAMPTZ         NOT NULL DEFAULT NOW(),
    updated_at                  TIMESTAMPTZ         NOT NULL DEFAULT NOW(),

    CONSTRAINT videos_duration_positive       CHECK (duration_seconds IS NULL OR duration_seconds > 0),
    CONSTRAINT videos_file_size_positive      CHECK (file_size_bytes IS NULL OR file_size_bytes > 0),
    CONSTRAINT videos_frame_rate_positive     CHECK (frame_rate_analyzed > 0)
);

COMMENT ON TABLE  videos                        IS 'One row per video submitted for moderation. Central entity that all analysis, decisions, and jobs reference.';
COMMENT ON COLUMN videos.source_url             IS 'Original URL or S3 path as provided by the API caller. Never mutated after creation.';
COMMENT ON COLUMN videos.s3_key                 IS 'Path in VidSafe''s own S3 bucket where the canonical copy is stored after ingestion.';
COMMENT ON COLUMN videos.external_id            IS 'Caller''s own identifier — echoed back in webhooks for easy correlation.';
COMMENT ON COLUMN videos.frame_rate_analyzed    IS 'Frames-per-second used when extracting frames for visual analysis (default 5).';
COMMENT ON COLUMN videos.metadata               IS 'Caller-supplied JSONB: platform name, content creator ID, category, region, etc.';
COMMENT ON COLUMN videos.deleted_at             IS 'Soft delete timestamp. Null = active. Set instead of hard-deleting for audit compliance.';

-- ---------------------------------------------------------------------------
-- updated_at auto-maintenance triggers
-- ---------------------------------------------------------------------------
CREATE OR REPLACE FUNCTION set_updated_at()
RETURNS TRIGGER LANGUAGE plpgsql AS $$
BEGIN
    NEW.updated_at = NOW();
    RETURN NEW;
END;
$$;

DO $$ BEGIN
    CREATE TRIGGER organizations_updated_at
        BEFORE UPDATE ON organizations
        FOR EACH ROW EXECUTE FUNCTION set_updated_at();
EXCEPTION WHEN duplicate_object THEN NULL;
END $$;

DO $$ BEGIN
    CREATE TRIGGER users_updated_at
        BEFORE UPDATE ON users
        FOR EACH ROW EXECUTE FUNCTION set_updated_at();
EXCEPTION WHEN duplicate_object THEN NULL;
END $$;

DO $$ BEGIN
    CREATE TRIGGER videos_updated_at
        BEFORE UPDATE ON videos
        FOR EACH ROW EXECUTE FUNCTION set_updated_at();
EXCEPTION WHEN duplicate_object THEN NULL;
END $$;
