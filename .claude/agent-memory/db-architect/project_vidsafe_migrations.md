---
name: VidSafe migration set — structure and cross-file dependencies
description: Documents the 10-file Supabase migration set for VidSafe, key design decisions, and cross-migration FK ordering gotcha
type: project
---

Migration set written 2026-03-22. All 10 files live at `supabase/migrations/`.

File order and contents:
- 00001: all 14 enums (plan, user_role, video_source, video_status, video_priority, decision_action, policy_status, review_severity, review_status, moderator_action, api_key_status, webhook_status, job_type, job_status)
- 00002: organizations, users, videos + set_updated_at() trigger function
- 00003: visual_analysis_results, audio_analysis_results, signal_fusion_results, moderation_decisions
- 00004: moderation_policies, alert_configs + deferred FK moderation_decisions.policy_id -> moderation_policies
- 00005: review_queue_items, moderator_actions
- 00006: api_keys, webhook_endpoints, webhook_deliveries
- 00007: analytics_daily, audit_logs, ai_decision_logs, processing_jobs
- 00008: all indexes (42 total including partial indexes for high-score rows and worker polling)
- 00009: RLS enable + policies on all 18 tables; current_org_id() helper function
- 00010: seed data — demo org UUID 00000000-0000-0000-0000-000000000001, admin@vidsafe.demo, Default Policy v1 (active), alert_config

**Why:** moderation_decisions (migration 3) references moderation_policies (migration 4). Inline FK was not possible. Solution: policy_id column declared without FK in 00003; `ALTER TABLE ... ADD CONSTRAINT` added at end of 00004.

**How to apply:** This pattern (declare column, add FK later) should be reused any time there is a circular or forward dependency between migrations.

Key design decisions:
- processing_jobs has RLS enabled but NO permissive policies — acts as hard deny for user sessions; only service role accesses it
- api_keys, audit_logs, ai_decision_logs are admin-only via RLS role check against users table
- Partial indexes on nsfw_score > 0.5 and overall_toxicity > 0.5 — only high-risk rows are queried in evidence review
- analytics_daily has no write policy for users — read-only; nightly rollup job uses service role
- set_updated_at() trigger function is created once in 00002 and reused by all subsequent tables
