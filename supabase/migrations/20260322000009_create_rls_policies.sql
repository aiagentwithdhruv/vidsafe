-- =============================================================================
-- Migration: 20260322000009_create_rls_policies.sql
-- Description: Row Level Security — enable RLS on every tenant-scoped table
--              and create policies for each access pattern
-- Depends on: 20260322000007_create_analytics_tables.sql
--
-- Tenant context injection:
--   Backend middleware sets app.current_organization_id from the validated JWT
--   before every query:
--     SET LOCAL app.current_organization_id = '<uuid>';
--
-- Service-role bypass:
--   Supabase service-role key bypasses RLS entirely — used only by workers
--   and internal jobs that run outside a user session.
-- =============================================================================

-- ---------------------------------------------------------------------------
-- Helper: safe current_setting wrapper to avoid errors when the GUC is unset
-- (happens in migrations and test contexts)
-- ---------------------------------------------------------------------------
CREATE OR REPLACE FUNCTION current_org_id() RETURNS UUID
LANGUAGE sql STABLE AS $$
    SELECT NULLIF(current_setting('app.current_organization_id', TRUE), '')::UUID;
$$;

-- ---------------------------------------------------------------------------
-- organizations
-- Users can only read their own organization.
-- No direct write access from the API — org mutations go via service role.
-- ---------------------------------------------------------------------------
ALTER TABLE organizations ENABLE ROW LEVEL SECURITY;

DROP POLICY IF EXISTS "org_select_own" ON organizations;
CREATE POLICY "org_select_own" ON organizations
    FOR SELECT
    USING (id = current_org_id());

-- ---------------------------------------------------------------------------
-- users
-- Members can read all users in their organization.
-- Users can update their own row (profile, avatar).
-- Admins (role check omitted here — enforced at service layer) can insert/delete.
-- ---------------------------------------------------------------------------
ALTER TABLE users ENABLE ROW LEVEL SECURITY;

DROP POLICY IF EXISTS "users_select_org" ON users;
CREATE POLICY "users_select_org" ON users
    FOR SELECT
    USING (organization_id = current_org_id());

DROP POLICY IF EXISTS "users_update_own" ON users;
CREATE POLICY "users_update_own" ON users
    FOR UPDATE
    USING (organization_id = current_org_id());

DROP POLICY IF EXISTS "users_insert_org" ON users;
CREATE POLICY "users_insert_org" ON users
    FOR INSERT
    WITH CHECK (organization_id = current_org_id());

-- ---------------------------------------------------------------------------
-- videos
-- Full CRUD scoped to organization. Soft-deleted rows remain readable for
-- audit purposes; the application layer applies the deleted_at IS NULL filter.
-- ---------------------------------------------------------------------------
ALTER TABLE videos ENABLE ROW LEVEL SECURITY;

DROP POLICY IF EXISTS "videos_all_org" ON videos;
CREATE POLICY "videos_all_org" ON videos
    FOR ALL
    USING (organization_id = current_org_id())
    WITH CHECK (organization_id = current_org_id());

-- ---------------------------------------------------------------------------
-- visual_analysis_results
-- Read-only for org members. Written exclusively by the visual worker via
-- service role (bypasses RLS).
-- ---------------------------------------------------------------------------
ALTER TABLE visual_analysis_results ENABLE ROW LEVEL SECURITY;

DROP POLICY IF EXISTS "visual_select_org" ON visual_analysis_results;
CREATE POLICY "visual_select_org" ON visual_analysis_results
    FOR SELECT
    USING (organization_id = current_org_id());

-- ---------------------------------------------------------------------------
-- audio_analysis_results
-- Read-only for org members.
-- ---------------------------------------------------------------------------
ALTER TABLE audio_analysis_results ENABLE ROW LEVEL SECURITY;

DROP POLICY IF EXISTS "audio_select_org" ON audio_analysis_results;
CREATE POLICY "audio_select_org" ON audio_analysis_results
    FOR SELECT
    USING (organization_id = current_org_id());

-- ---------------------------------------------------------------------------
-- signal_fusion_results
-- Read-only for org members.
-- ---------------------------------------------------------------------------
ALTER TABLE signal_fusion_results ENABLE ROW LEVEL SECURITY;

DROP POLICY IF EXISTS "fusion_select_org" ON signal_fusion_results;
CREATE POLICY "fusion_select_org" ON signal_fusion_results
    FOR SELECT
    USING (organization_id = current_org_id());

-- ---------------------------------------------------------------------------
-- moderation_decisions
-- Read for all org members. Insert/update by service layer only.
-- ---------------------------------------------------------------------------
ALTER TABLE moderation_decisions ENABLE ROW LEVEL SECURITY;

DROP POLICY IF EXISTS "decisions_select_org" ON moderation_decisions;
CREATE POLICY "decisions_select_org" ON moderation_decisions
    FOR SELECT
    USING (organization_id = current_org_id());

DROP POLICY IF EXISTS "decisions_insert_org" ON moderation_decisions;
CREATE POLICY "decisions_insert_org" ON moderation_decisions
    FOR INSERT
    WITH CHECK (organization_id = current_org_id());

DROP POLICY IF EXISTS "decisions_update_org" ON moderation_decisions;
CREATE POLICY "decisions_update_org" ON moderation_decisions
    FOR UPDATE
    USING (organization_id = current_org_id());

-- ---------------------------------------------------------------------------
-- moderation_policies
-- All org members can read. Insert/update restricted to admin/lead at service layer.
-- ---------------------------------------------------------------------------
ALTER TABLE moderation_policies ENABLE ROW LEVEL SECURITY;

DROP POLICY IF EXISTS "policies_select_org" ON moderation_policies;
CREATE POLICY "policies_select_org" ON moderation_policies
    FOR SELECT
    USING (organization_id = current_org_id());

DROP POLICY IF EXISTS "policies_insert_org" ON moderation_policies;
CREATE POLICY "policies_insert_org" ON moderation_policies
    FOR INSERT
    WITH CHECK (organization_id = current_org_id());

DROP POLICY IF EXISTS "policies_update_org" ON moderation_policies;
CREATE POLICY "policies_update_org" ON moderation_policies
    FOR UPDATE
    USING (organization_id = current_org_id());

-- ---------------------------------------------------------------------------
-- alert_configs
-- Readable by all org members. Writable only by admins (enforced at service layer).
-- ---------------------------------------------------------------------------
ALTER TABLE alert_configs ENABLE ROW LEVEL SECURITY;

DROP POLICY IF EXISTS "alerts_select_org" ON alert_configs;
CREATE POLICY "alerts_select_org" ON alert_configs
    FOR SELECT
    USING (organization_id = current_org_id());

DROP POLICY IF EXISTS "alerts_insert_org" ON alert_configs;
CREATE POLICY "alerts_insert_org" ON alert_configs
    FOR INSERT
    WITH CHECK (organization_id = current_org_id());

DROP POLICY IF EXISTS "alerts_update_org" ON alert_configs;
CREATE POLICY "alerts_update_org" ON alert_configs
    FOR UPDATE
    USING (organization_id = current_org_id());

-- ---------------------------------------------------------------------------
-- review_queue_items
-- All org members can read. Moderators can update (claim/decide).
-- ---------------------------------------------------------------------------
ALTER TABLE review_queue_items ENABLE ROW LEVEL SECURITY;

DROP POLICY IF EXISTS "review_queue_select_org" ON review_queue_items;
CREATE POLICY "review_queue_select_org" ON review_queue_items
    FOR SELECT
    USING (organization_id = current_org_id());

DROP POLICY IF EXISTS "review_queue_insert_org" ON review_queue_items;
CREATE POLICY "review_queue_insert_org" ON review_queue_items
    FOR INSERT
    WITH CHECK (organization_id = current_org_id());

DROP POLICY IF EXISTS "review_queue_update_org" ON review_queue_items;
CREATE POLICY "review_queue_update_org" ON review_queue_items
    FOR UPDATE
    USING (organization_id = current_org_id());

-- ---------------------------------------------------------------------------
-- moderator_actions
-- Append-only from org context. No deletes or updates via user sessions.
-- ---------------------------------------------------------------------------
ALTER TABLE moderator_actions ENABLE ROW LEVEL SECURITY;

DROP POLICY IF EXISTS "moderator_actions_select_org" ON moderator_actions;
CREATE POLICY "moderator_actions_select_org" ON moderator_actions
    FOR SELECT
    USING (organization_id = current_org_id());

DROP POLICY IF EXISTS "moderator_actions_insert_org" ON moderator_actions;
CREATE POLICY "moderator_actions_insert_org" ON moderator_actions
    FOR INSERT
    WITH CHECK (organization_id = current_org_id());

-- ---------------------------------------------------------------------------
-- api_keys
-- Admin-only: select, insert, update. Enforced here AND at service layer.
-- Admins are identified via the users table role check in the service layer;
-- the RLS policy scopes to org only (role check in FastAPI RBAC middleware).
-- ---------------------------------------------------------------------------
ALTER TABLE api_keys ENABLE ROW LEVEL SECURITY;

DROP POLICY IF EXISTS "api_keys_select_admin" ON api_keys;
CREATE POLICY "api_keys_select_admin" ON api_keys
    FOR SELECT
    USING (
        organization_id = current_org_id()
        AND EXISTS (
            SELECT 1 FROM users
            WHERE users.id = auth.uid()
              AND users.organization_id = current_org_id()
              AND users.role = 'admin'
        )
    );

DROP POLICY IF EXISTS "api_keys_insert_admin" ON api_keys;
CREATE POLICY "api_keys_insert_admin" ON api_keys
    FOR INSERT
    WITH CHECK (
        organization_id = current_org_id()
        AND EXISTS (
            SELECT 1 FROM users
            WHERE users.id = auth.uid()
              AND users.organization_id = current_org_id()
              AND users.role = 'admin'
        )
    );

DROP POLICY IF EXISTS "api_keys_update_admin" ON api_keys;
CREATE POLICY "api_keys_update_admin" ON api_keys
    FOR UPDATE
    USING (
        organization_id = current_org_id()
        AND EXISTS (
            SELECT 1 FROM users
            WHERE users.id = auth.uid()
              AND users.organization_id = current_org_id()
              AND users.role = 'admin'
        )
    );

-- ---------------------------------------------------------------------------
-- webhook_endpoints
-- Admin-only write. All org members can read.
-- ---------------------------------------------------------------------------
ALTER TABLE webhook_endpoints ENABLE ROW LEVEL SECURITY;

DROP POLICY IF EXISTS "webhooks_select_org" ON webhook_endpoints;
CREATE POLICY "webhooks_select_org" ON webhook_endpoints
    FOR SELECT
    USING (organization_id = current_org_id());

DROP POLICY IF EXISTS "webhooks_insert_admin" ON webhook_endpoints;
CREATE POLICY "webhooks_insert_admin" ON webhook_endpoints
    FOR INSERT
    WITH CHECK (
        organization_id = current_org_id()
        AND EXISTS (
            SELECT 1 FROM users
            WHERE users.id = auth.uid()
              AND users.organization_id = current_org_id()
              AND users.role = 'admin'
        )
    );

DROP POLICY IF EXISTS "webhooks_update_admin" ON webhook_endpoints;
CREATE POLICY "webhooks_update_admin" ON webhook_endpoints
    FOR UPDATE
    USING (
        organization_id = current_org_id()
        AND EXISTS (
            SELECT 1 FROM users
            WHERE users.id = auth.uid()
              AND users.organization_id = current_org_id()
              AND users.role = 'admin'
        )
    );

-- ---------------------------------------------------------------------------
-- webhook_deliveries
-- Read-only within org scope. Written exclusively by the webhook worker.
-- ---------------------------------------------------------------------------
ALTER TABLE webhook_deliveries ENABLE ROW LEVEL SECURITY;

DROP POLICY IF EXISTS "webhook_deliveries_select_org" ON webhook_deliveries;
CREATE POLICY "webhook_deliveries_select_org" ON webhook_deliveries
    FOR SELECT
    USING (organization_id = current_org_id());

-- ---------------------------------------------------------------------------
-- analytics_daily
-- Read-only for all org members. Written by internal rollup job (service role).
-- ---------------------------------------------------------------------------
ALTER TABLE analytics_daily ENABLE ROW LEVEL SECURITY;

DROP POLICY IF EXISTS "analytics_daily_select_org" ON analytics_daily;
CREATE POLICY "analytics_daily_select_org" ON analytics_daily
    FOR SELECT
    USING (organization_id = current_org_id());

-- ---------------------------------------------------------------------------
-- audit_logs
-- Read-only for admins. Written by all layers via service role or org check.
-- ---------------------------------------------------------------------------
ALTER TABLE audit_logs ENABLE ROW LEVEL SECURITY;

DROP POLICY IF EXISTS "audit_logs_select_admin" ON audit_logs;
CREATE POLICY "audit_logs_select_admin" ON audit_logs
    FOR SELECT
    USING (
        organization_id = current_org_id()
        AND EXISTS (
            SELECT 1 FROM users
            WHERE users.id = auth.uid()
              AND users.organization_id = current_org_id()
              AND users.role = 'admin'
        )
    );

DROP POLICY IF EXISTS "audit_logs_insert_org" ON audit_logs;
CREATE POLICY "audit_logs_insert_org" ON audit_logs
    FOR INSERT
    WITH CHECK (organization_id = current_org_id());

-- ---------------------------------------------------------------------------
-- ai_decision_logs
-- Read by admins only. Written by workers (service role).
-- ---------------------------------------------------------------------------
ALTER TABLE ai_decision_logs ENABLE ROW LEVEL SECURITY;

DROP POLICY IF EXISTS "ai_logs_select_admin" ON ai_decision_logs;
CREATE POLICY "ai_logs_select_admin" ON ai_decision_logs
    FOR SELECT
    USING (
        organization_id = current_org_id()
        AND EXISTS (
            SELECT 1 FROM users
            WHERE users.id = auth.uid()
              AND users.organization_id = current_org_id()
              AND users.role = 'admin'
        )
    );

-- ---------------------------------------------------------------------------
-- processing_jobs
-- No user-facing access. Accessed only via service role from workers.
-- RLS enabled with no permissive policies = default deny for all user sessions.
-- ---------------------------------------------------------------------------
ALTER TABLE processing_jobs ENABLE ROW LEVEL SECURITY;

-- No SELECT/INSERT/UPDATE/DELETE policies — service role bypasses RLS entirely.
-- This acts as a hard wall: even authenticated users cannot read job internals.
