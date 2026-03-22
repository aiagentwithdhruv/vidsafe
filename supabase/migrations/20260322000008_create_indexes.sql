-- =============================================================================
-- Migration: 20260322000008_create_indexes.sql
-- Description: All indexes for query performance — foreign keys, filters,
--              composite lookups, and partial indexes
-- Depends on: 20260322000007_create_analytics_tables.sql
-- =============================================================================

-- ---------------------------------------------------------------------------
-- organizations
-- ---------------------------------------------------------------------------
-- slug is already unique (created with UNIQUE constraint = implicit index)

-- ---------------------------------------------------------------------------
-- users
-- ---------------------------------------------------------------------------
CREATE INDEX IF NOT EXISTS idx_users_organization_id
    ON users (organization_id);

CREATE INDEX IF NOT EXISTS idx_users_role
    ON users (role);

-- email uniqueness per org already covered by the unique constraint index

-- ---------------------------------------------------------------------------
-- videos
-- ---------------------------------------------------------------------------
CREATE INDEX IF NOT EXISTS idx_videos_organization_id
    ON videos (organization_id);

CREATE INDEX IF NOT EXISTS idx_videos_status
    ON videos (status);

-- External ID lookup — callers correlate results by their own video ID
CREATE INDEX IF NOT EXISTS idx_videos_external_id
    ON videos (organization_id, external_id)
    WHERE external_id IS NOT NULL;

CREATE INDEX IF NOT EXISTS idx_videos_priority
    ON videos (priority);

-- Dashboard time-range queries
CREATE INDEX IF NOT EXISTS idx_videos_created_at
    ON videos (created_at DESC);

-- Soft-delete filter — most queries add WHERE deleted_at IS NULL
CREATE INDEX IF NOT EXISTS idx_videos_deleted_at
    ON videos (deleted_at)
    WHERE deleted_at IS NOT NULL;

-- Combined index for the most common list query pattern:
-- org + not-deleted + sorted by time
CREATE INDEX IF NOT EXISTS idx_videos_org_active_created
    ON videos (organization_id, created_at DESC)
    WHERE deleted_at IS NULL;

-- ---------------------------------------------------------------------------
-- visual_analysis_results
-- ---------------------------------------------------------------------------
CREATE INDEX IF NOT EXISTS idx_visual_video_id
    ON visual_analysis_results (video_id);

CREATE INDEX IF NOT EXISTS idx_visual_organization_id
    ON visual_analysis_results (organization_id);

CREATE INDEX IF NOT EXISTS idx_visual_frame_index
    ON visual_analysis_results (video_id, frame_index);

-- Partial index — only high-risk frames are queried during evidence review
CREATE INDEX IF NOT EXISTS idx_visual_nsfw_high
    ON visual_analysis_results (video_id, nsfw_score DESC)
    WHERE nsfw_score > 0.5;

-- ---------------------------------------------------------------------------
-- audio_analysis_results
-- ---------------------------------------------------------------------------
-- video_id unique constraint covers the primary lookup
CREATE INDEX IF NOT EXISTS idx_audio_organization_id
    ON audio_analysis_results (organization_id);

-- Partial index for high-toxicity audio review
CREATE INDEX IF NOT EXISTS idx_audio_toxicity_high
    ON audio_analysis_results (video_id, overall_toxicity DESC)
    WHERE overall_toxicity > 0.5;

-- ---------------------------------------------------------------------------
-- signal_fusion_results
-- ---------------------------------------------------------------------------
-- video_id unique constraint covers the primary lookup
CREATE INDEX IF NOT EXISTS idx_fusion_organization_id
    ON signal_fusion_results (organization_id);

-- ---------------------------------------------------------------------------
-- moderation_decisions
-- ---------------------------------------------------------------------------
CREATE INDEX IF NOT EXISTS idx_decisions_organization_id
    ON moderation_decisions (organization_id);

-- video_id unique constraint covers per-video lookup

CREATE INDEX IF NOT EXISTS idx_decisions_action
    ON moderation_decisions (organization_id, action);

CREATE INDEX IF NOT EXISTS idx_decisions_auto_moderated
    ON moderation_decisions (organization_id, auto_moderated);

CREATE INDEX IF NOT EXISTS idx_decisions_decided_at
    ON moderation_decisions (organization_id, decided_at DESC);

-- ---------------------------------------------------------------------------
-- moderation_policies
-- ---------------------------------------------------------------------------
CREATE INDEX IF NOT EXISTS idx_policies_organization_id
    ON moderation_policies (organization_id);

CREATE INDEX IF NOT EXISTS idx_policies_status
    ON moderation_policies (organization_id, status);

-- (organization_id, version) unique constraint already indexed

-- ---------------------------------------------------------------------------
-- alert_configs
-- ---------------------------------------------------------------------------
-- organization_id unique constraint already indexed

-- ---------------------------------------------------------------------------
-- review_queue_items
-- ---------------------------------------------------------------------------
CREATE INDEX IF NOT EXISTS idx_review_organization_id
    ON review_queue_items (organization_id);

-- Primary queue polling query: pending items for an org sorted by priority
CREATE INDEX IF NOT EXISTS idx_review_queue_poll
    ON review_queue_items (organization_id, priority_score DESC)
    WHERE status = 'pending';

CREATE INDEX IF NOT EXISTS idx_review_status
    ON review_queue_items (organization_id, status);

CREATE INDEX IF NOT EXISTS idx_review_severity
    ON review_queue_items (organization_id, severity);

-- Age of items in queue
CREATE INDEX IF NOT EXISTS idx_review_created_at
    ON review_queue_items (created_at DESC);

-- Items claimed by a specific moderator
CREATE INDEX IF NOT EXISTS idx_review_claimed_by
    ON review_queue_items (claimed_by)
    WHERE claimed_by IS NOT NULL;

-- ---------------------------------------------------------------------------
-- moderator_actions
-- ---------------------------------------------------------------------------
CREATE INDEX IF NOT EXISTS idx_moderator_actions_organization_id
    ON moderator_actions (organization_id);

CREATE INDEX IF NOT EXISTS idx_moderator_actions_moderator_id
    ON moderator_actions (organization_id, moderator_id);

CREATE INDEX IF NOT EXISTS idx_moderator_actions_video_id
    ON moderator_actions (video_id);

CREATE INDEX IF NOT EXISTS idx_moderator_actions_created_at
    ON moderator_actions (organization_id, created_at DESC);

-- ---------------------------------------------------------------------------
-- api_keys
-- ---------------------------------------------------------------------------
CREATE INDEX IF NOT EXISTS idx_api_keys_organization_id
    ON api_keys (organization_id);

-- key_hash unique constraint already indexed (primary auth lookup)

CREATE INDEX IF NOT EXISTS idx_api_keys_prefix
    ON api_keys (key_prefix);

-- Only active keys need fast lookup
CREATE INDEX IF NOT EXISTS idx_api_keys_status
    ON api_keys (organization_id, status);

-- ---------------------------------------------------------------------------
-- webhook_endpoints
-- ---------------------------------------------------------------------------
CREATE INDEX IF NOT EXISTS idx_webhooks_organization_id
    ON webhook_endpoints (organization_id);

CREATE INDEX IF NOT EXISTS idx_webhooks_status
    ON webhook_endpoints (organization_id, status);

-- ---------------------------------------------------------------------------
-- webhook_deliveries
-- ---------------------------------------------------------------------------
CREATE INDEX IF NOT EXISTS idx_webhook_deliveries_webhook_id
    ON webhook_deliveries (webhook_id);

CREATE INDEX IF NOT EXISTS idx_webhook_deliveries_organization_id
    ON webhook_deliveries (organization_id);

CREATE INDEX IF NOT EXISTS idx_webhook_deliveries_video_id
    ON webhook_deliveries (video_id)
    WHERE video_id IS NOT NULL;

-- Failed delivery lookup (for retry scheduler)
CREATE INDEX IF NOT EXISTS idx_webhook_deliveries_failed
    ON webhook_deliveries (webhook_id, created_at DESC)
    WHERE success = FALSE;

CREATE INDEX IF NOT EXISTS idx_webhook_deliveries_created_at
    ON webhook_deliveries (created_at DESC);

-- ---------------------------------------------------------------------------
-- analytics_daily
-- ---------------------------------------------------------------------------
-- (organization_id, date) unique constraint already indexed

CREATE INDEX IF NOT EXISTS idx_analytics_daily_date
    ON analytics_daily (date DESC);

-- ---------------------------------------------------------------------------
-- audit_logs
-- ---------------------------------------------------------------------------
CREATE INDEX IF NOT EXISTS idx_audit_logs_organization_id
    ON audit_logs (organization_id);

CREATE INDEX IF NOT EXISTS idx_audit_logs_actor_id
    ON audit_logs (actor_id)
    WHERE actor_id IS NOT NULL;

CREATE INDEX IF NOT EXISTS idx_audit_logs_resource
    ON audit_logs (organization_id, resource_type, resource_id)
    WHERE resource_id IS NOT NULL;

CREATE INDEX IF NOT EXISTS idx_audit_logs_action
    ON audit_logs (organization_id, action);

CREATE INDEX IF NOT EXISTS idx_audit_logs_created_at
    ON audit_logs (organization_id, created_at DESC);

-- ---------------------------------------------------------------------------
-- ai_decision_logs
-- ---------------------------------------------------------------------------
CREATE INDEX IF NOT EXISTS idx_ai_logs_organization_id
    ON ai_decision_logs (organization_id);

CREATE INDEX IF NOT EXISTS idx_ai_logs_video_id
    ON ai_decision_logs (video_id);

CREATE INDEX IF NOT EXISTS idx_ai_logs_stage
    ON ai_decision_logs (organization_id, stage);

CREATE INDEX IF NOT EXISTS idx_ai_logs_model
    ON ai_decision_logs (model);

CREATE INDEX IF NOT EXISTS idx_ai_logs_created_at
    ON ai_decision_logs (organization_id, created_at DESC);

-- Cost rollup query: org + date range + stage
CREATE INDEX IF NOT EXISTS idx_ai_logs_cost_rollup
    ON ai_decision_logs (organization_id, created_at DESC, stage, cost_usd);

-- ---------------------------------------------------------------------------
-- processing_jobs
-- ---------------------------------------------------------------------------
CREATE INDEX IF NOT EXISTS idx_jobs_video_id
    ON processing_jobs (video_id);

CREATE INDEX IF NOT EXISTS idx_jobs_organization_id
    ON processing_jobs (organization_id);

CREATE INDEX IF NOT EXISTS idx_jobs_type_status
    ON processing_jobs (job_type, status);

-- Worker polling query: queued jobs of a given type
CREATE INDEX IF NOT EXISTS idx_jobs_worker_poll
    ON processing_jobs (job_type, created_at ASC)
    WHERE status = 'queued';

CREATE INDEX IF NOT EXISTS idx_jobs_created_at
    ON processing_jobs (created_at DESC);
