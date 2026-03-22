-- =============================================================================
-- Migration: 20260322000010_seed_data.sql
-- Description: Development and demo seed data for VidSafe
--              Uses fixed UUIDs so seeds are idempotent (ON CONFLICT DO NOTHING)
-- Depends on: 20260322000009_create_rls_policies.sql
--
-- WARNING: This file seeds test data only.
--          NEVER run against production without stripping this file from the
--          migration set (use supabase/seed.sql for local dev instead).
-- =============================================================================

-- ---------------------------------------------------------------------------
-- Seed: Demo Organization
-- ---------------------------------------------------------------------------
INSERT INTO organizations (
    id,
    name,
    slug,
    plan,
    settings,
    monthly_minutes_quota,
    monthly_minutes_used
)
VALUES (
    '00000000-0000-0000-0000-000000000001',
    'VidSafe Demo',
    'vidsafe-demo',
    'starter',
    jsonb_build_object(
        'timezone',                     'UTC',
        'digest_hour_utc',              8,
        'default_frame_rate',           5,
        'notify_on_critical',           true,
        'auto_moderate_threshold',      0.95
    ),
    500,    -- 500 minutes/month quota
    0       -- nothing used yet
)
ON CONFLICT (id) DO NOTHING;

-- ---------------------------------------------------------------------------
-- Seed: Admin User
-- Note: password hash is not set here — Supabase Auth manages credentials.
--       This row is the profile/RBAC record linked to the auth.users row.
--       In local dev the auth user is created via `supabase auth sign-up`
--       or the Supabase dashboard.
-- ---------------------------------------------------------------------------
INSERT INTO users (
    id,
    organization_id,
    email,
    display_name,
    role
)
VALUES (
    '00000000-0000-0000-0000-000000000010',
    '00000000-0000-0000-0000-000000000001',
    'admin@vidsafe.demo',
    'Demo Admin',
    'admin'
)
ON CONFLICT (organization_id, email) DO NOTHING;

-- Seed: Demo Moderator
INSERT INTO users (
    id,
    organization_id,
    email,
    display_name,
    role
)
VALUES (
    '00000000-0000-0000-0000-000000000011',
    '00000000-0000-0000-0000-000000000001',
    'moderator@vidsafe.demo',
    'Demo Moderator',
    'moderator'
)
ON CONFLICT (organization_id, email) DO NOTHING;

-- ---------------------------------------------------------------------------
-- Seed: Default Moderation Policy (version 1 — active)
-- These are conservative baseline thresholds suitable for most platforms.
-- ---------------------------------------------------------------------------
INSERT INTO moderation_policies (
    id,
    organization_id,
    name,
    version,
    status,
    thresholds,
    auto_moderate_confidence,
    keyword_blocklist,
    keyword_allowlist,
    enabled_categories,
    created_by,
    activated_at
)
VALUES (
    '00000000-0000-0000-0000-000000000020',
    '00000000-0000-0000-0000-000000000001',
    'Default Policy',
    1,
    'active',
    jsonb_build_object(
        'nudity',       0.80,   -- explicit nudity
        'violence',     0.70,   -- graphic violence
        'weapons',      0.75,   -- visible weapons
        'hate_speech',  0.70,   -- hate speech
        'profanity',    0.85,   -- profanity (higher threshold = more lenient)
        'toxicity',     0.75,   -- general toxicity
        'self_harm',    0.65,   -- self-harm content (stricter)
        'drugs',        0.80    -- drug use/paraphernalia
    ),
    0.95,   -- auto-moderate only when confidence >= 95%
    ARRAY[
        -- Zero-tolerance blocklist — any match auto-flags regardless of scores
        'csam', 'child abuse', 'terrorism', 'isis', 'snuff'
    ],
    ARRAY[
        -- Safe-harbor allowlist — suppress flagging for these terms
        'documentary', 'news', 'educational', 'medical'
    ],
    ARRAY[
        'nudity', 'violence', 'weapons', 'hate_speech',
        'profanity', 'toxicity', 'self_harm', 'drugs'
    ],
    '00000000-0000-0000-0000-000000000010',
    NOW()
)
ON CONFLICT (id) DO NOTHING;

-- ---------------------------------------------------------------------------
-- Seed: Alert Configuration (defaults)
-- ---------------------------------------------------------------------------
INSERT INTO alert_configs (
    id,
    organization_id,
    slack_webhook_url,
    email_recipients,
    email_digest_enabled,
    critical_alert_categories,
    queue_threshold,
    enabled
)
VALUES (
    '00000000-0000-0000-0000-000000000030',
    '00000000-0000-0000-0000-000000000001',
    NULL,   -- no Slack URL in demo — configure in dashboard
    ARRAY['admin@vidsafe.demo'],
    TRUE,
    ARRAY['csam', 'terrorism', 'self_harm'],   -- immediate alert for critical categories
    50,     -- alert when queue exceeds 50 items
    TRUE
)
ON CONFLICT (organization_id) DO NOTHING;

-- ---------------------------------------------------------------------------
-- Verify seed data (informational — will appear in migration output)
-- ---------------------------------------------------------------------------
DO $$
DECLARE
    org_count   INT;
    user_count  INT;
    policy_count INT;
BEGIN
    SELECT COUNT(*) INTO org_count    FROM organizations WHERE id = '00000000-0000-0000-0000-000000000001';
    SELECT COUNT(*) INTO user_count   FROM users WHERE organization_id = '00000000-0000-0000-0000-000000000001';
    SELECT COUNT(*) INTO policy_count FROM moderation_policies WHERE organization_id = '00000000-0000-0000-0000-000000000001';

    RAISE NOTICE 'Seed verification — organizations: %, users: %, policies: %',
        org_count, user_count, policy_count;
END $$;
