# Database Schema: VidSafe — AI Video Intelligence & Content Moderation

## Overview

The application uses **Supabase (PostgreSQL)** as the primary data store. This document describes the logical schema for VidSafe. All schema changes must be applied via migrations. Data is consumed by the **Moderation Dashboard** (web) and **REST API** (external platforms). Auth and RBAC scope access per interface.

---

## Conventions

- **Primary keys:** UUID `id` for all main entities.
- **Timestamps:** `created_at`, `updated_at` (timestamptz) on all core tables.
- **Soft delete:** Use `deleted_at` (timestamptz, nullable) where soft delete is required; filter in queries.
- **Tenancy:** Include `organization_id` on all business data tables; enforce via RLS.
- **Indexes:** Add indexes for foreign keys, common filters (status, decision, organization_id, created_at), and search.
- **JSONB:** Use for flexible/extensible fields (metadata, analysis results, policy config).

---

## Core Entities

### organizations

- **Purpose:** Multi-tenant isolation; one row per customer/org.
- **Key columns:** `id` (uuid PK), `name` (text NOT NULL), `slug` (text UNIQUE), `plan` (enum: starter, pro, enterprise), `settings` (jsonb — default thresholds, notification prefs), `monthly_minutes_quota` (int), `monthly_minutes_used` (int DEFAULT 0), `created_at` (timestamptz), `updated_at` (timestamptz).
- **Indexes:** `slug` (unique).
- **Notes:** RLS policies scope all data by `organization_id`.

### users

- **Purpose:** Identity for dashboard users (moderators, admins, leads).
- **Key columns:** `id` (uuid PK), `organization_id` (uuid FK -> organizations), `email` (text NOT NULL), `display_name` (text), `role` (enum: admin, moderator, lead, viewer), `avatar_url` (text nullable), `last_login_at` (timestamptz nullable), `created_at` (timestamptz), `updated_at` (timestamptz).
- **Indexes:** `organization_id`, `email` (unique per org), `role`.

### videos

- **Purpose:** Core entity — each video submitted for moderation.
- **Key columns:** `id` (uuid PK), `organization_id` (uuid FK -> organizations), `source_type` (enum: upload, url, s3), `source_url` (text — original URL or S3 path), `s3_key` (text nullable — stored copy in VidSafe S3), `external_id` (text nullable — platform's video ID), `status` (enum: pending, ingesting, extracting, analyzing_visual, analyzing_audio, fusing, decided, failed, cancelled), `duration_seconds` (float nullable), `file_size_bytes` (bigint nullable), `mime_type` (text nullable), `frame_count_extracted` (int nullable), `frame_rate_analyzed` (int DEFAULT 5), `callback_url` (text nullable), `priority` (enum: normal, high), `metadata` (jsonb — platform-specific data), `error_message` (text nullable), `processing_started_at` (timestamptz nullable), `processing_completed_at` (timestamptz nullable), `created_at` (timestamptz), `updated_at` (timestamptz), `deleted_at` (timestamptz nullable).
- **Indexes:** `organization_id`, `status`, `external_id`, `priority`, `created_at`, `deleted_at`.

### moderation_decisions

- **Purpose:** Final moderation decision for each video (one per video).
- **Key columns:** `id` (uuid PK), `organization_id` (uuid FK), `video_id` (uuid FK -> videos, UNIQUE), `action` (enum: approve, flag_for_review, restrict, remove), `confidence` (float — combined confidence 0.0-1.0), `auto_moderated` (boolean — true if decided without human), `categories` (text[] — array of flagged categories), `reasoning` (text — human-readable explanation), `policy_id` (uuid FK -> moderation_policies nullable), `policy_version` (int nullable), `decided_by` (uuid FK -> users nullable — null if auto-moderated), `decided_at` (timestamptz), `created_at` (timestamptz), `updated_at` (timestamptz).
- **Indexes:** `organization_id`, `video_id` (unique), `action`, `auto_moderated`, `decided_at`.

### visual_analysis_results

- **Purpose:** Per-frame visual analysis results from CV pipeline.
- **Key columns:** `id` (uuid PK), `organization_id` (uuid FK), `video_id` (uuid FK -> videos), `frame_index` (int), `timestamp_ms` (int — position in video), `frame_s3_key` (text nullable — S3 path to extracted frame image), `detections` (jsonb — array of {label, confidence, bbox, category}), `nsfw_score` (float — 0.0-1.0), `face_count` (int DEFAULT 0), `ocr_text` (text[] nullable), `scene_category` (text nullable), `model_versions` (jsonb — {yolo: "v8n", nsfw: "v1.2", ...}), `created_at` (timestamptz).
- **Indexes:** `video_id`, `organization_id`, `frame_index`, `nsfw_score` (where > 0.5).
- **Notes:** One row per analyzed frame. At 5 FPS for a 2-min video = 600 rows. Bulk insert. Consider partitioning for scale.

### audio_analysis_results

- **Purpose:** Audio analysis results per video.
- **Key columns:** `id` (uuid PK), `organization_id` (uuid FK), `video_id` (uuid FK -> videos, UNIQUE), `transcript` (text — full transcription), `language` (text — ISO 639-1), `overall_toxicity` (float — 0.0-1.0), `profanity_count` (int DEFAULT 0), `toxicity_segments` (jsonb — array of {start_ms, end_ms, text, score, categories}), `whisper_model` (text), `whisper_cost_usd` (float), `toxicity_model` (text), `toxicity_cost_usd` (float), `processing_time_ms` (int), `created_at` (timestamptz).
- **Indexes:** `video_id` (unique), `organization_id`, `overall_toxicity` (where > 0.5).

### signal_fusion_results

- **Purpose:** Combined scores from visual + audio analysis before policy application.
- **Key columns:** `id` (uuid PK), `organization_id` (uuid FK), `video_id` (uuid FK -> videos, UNIQUE), `visual_max_scores` (jsonb — {nudity: 0.85, violence: 0.72, weapons: 0.0, ...}), `audio_scores` (jsonb — {toxicity: 0.65, hate_speech: 0.91, profanity: 0.3, ...}), `combined_scores` (jsonb — {nudity: 0.85, violence: 0.72, hate_speech: 0.91, ...}), `combined_confidence` (float), `flagged_categories` (text[]), `fusion_algorithm` (text DEFAULT 'max_signal'), `created_at` (timestamptz).
- **Indexes:** `video_id` (unique), `organization_id`.

---

## Policy & Configuration

### moderation_policies

- **Purpose:** Configurable moderation policies per organization.
- **Key columns:** `id` (uuid PK), `organization_id` (uuid FK), `name` (text NOT NULL), `version` (int NOT NULL), `status` (enum: draft, active, archived), `thresholds` (jsonb — {nudity: 0.8, violence: 0.6, hate_speech: 0.7, ...}), `auto_moderate_confidence` (float DEFAULT 0.95), `keyword_blocklist` (text[] DEFAULT '{}'), `keyword_allowlist` (text[] DEFAULT '{}'), `enabled_categories` (text[] — which categories to check), `created_by` (uuid FK -> users), `activated_at` (timestamptz nullable), `created_at` (timestamptz), `updated_at` (timestamptz).
- **Indexes:** `organization_id`, `status`, (`organization_id`, `version` unique).
- **Constraint:** Only one `active` policy per organization at a time.

### alert_configs

- **Purpose:** Per-organization alert/notification configuration.
- **Key columns:** `id` (uuid PK), `organization_id` (uuid FK, UNIQUE), `slack_webhook_url` (text nullable), `email_recipients` (text[] DEFAULT '{}'), `email_digest_enabled` (boolean DEFAULT true), `critical_alert_categories` (text[] — categories that trigger immediate alert), `queue_threshold` (int DEFAULT 100 — alert when queue exceeds), `enabled` (boolean DEFAULT true), `created_at` (timestamptz), `updated_at` (timestamptz).
- **Indexes:** `organization_id` (unique).

---

## Review & Moderation Workflow

### review_queue_items

- **Purpose:** Human review queue for flagged videos.
- **Key columns:** `id` (uuid PK), `organization_id` (uuid FK), `video_id` (uuid FK -> videos), `severity` (enum: critical, high, medium, low), `categories` (text[] — flagged categories), `confidence` (float — fusion confidence), `status` (enum: pending, claimed, decided), `claimed_by` (uuid FK -> users nullable), `claimed_at` (timestamptz nullable), `priority_score` (float — computed from severity + wait time), `created_at` (timestamptz), `updated_at` (timestamptz).
- **Indexes:** `organization_id`, `status`, `severity`, `priority_score DESC`, `created_at`.

### moderator_actions

- **Purpose:** Audit trail for every moderator action.
- **Key columns:** `id` (uuid PK), `organization_id` (uuid FK), `video_id` (uuid FK -> videos), `review_item_id` (uuid FK -> review_queue_items nullable), `moderator_id` (uuid FK -> users), `action` (enum: approve, restrict, remove, skip, reassign), `reasoning` (text nullable), `categories_override` (text[] nullable), `time_spent_seconds` (int nullable), `created_at` (timestamptz).
- **Indexes:** `organization_id`, `moderator_id`, `video_id`, `created_at`.

---

## API & Integration

### api_keys

- **Purpose:** API key management for external platform access.
- **Key columns:** `id` (uuid PK), `organization_id` (uuid FK), `name` (text NOT NULL), `key_hash` (text NOT NULL — bcrypt/argon2 hash), `key_prefix` (text NOT NULL — first 8 chars for identification), `rate_limit_per_minute` (int DEFAULT 100), `allowed_origins` (text[] nullable), `status` (enum: active, revoked), `expires_at` (timestamptz nullable), `last_used_at` (timestamptz nullable), `total_requests` (bigint DEFAULT 0), `created_at` (timestamptz), `updated_at` (timestamptz).
- **Indexes:** `organization_id`, `key_hash` (unique), `key_prefix`, `status`.

### webhook_endpoints

- **Purpose:** Registered webhook URLs for async result delivery.
- **Key columns:** `id` (uuid PK), `organization_id` (uuid FK), `url` (text NOT NULL), `secret` (text NOT NULL — for HMAC signing), `events` (text[] — subscribed event types), `status` (enum: active, paused, failed), `failure_count` (int DEFAULT 0), `last_delivery_at` (timestamptz nullable), `created_at` (timestamptz), `updated_at` (timestamptz).
- **Indexes:** `organization_id`, `status`.

### webhook_deliveries

- **Purpose:** Delivery log for every webhook attempt.
- **Key columns:** `id` (uuid PK), `organization_id` (uuid FK), `webhook_id` (uuid FK -> webhook_endpoints), `video_id` (uuid FK -> videos nullable), `event` (text — event type), `payload` (jsonb), `response_status` (int nullable), `response_body` (text nullable), `attempt` (int DEFAULT 1), `success` (boolean), `delivered_at` (timestamptz), `created_at` (timestamptz).
- **Indexes:** `webhook_id`, `organization_id`, `video_id`, `success`, `created_at`.

---

## Analytics & Audit

### analytics_daily

- **Purpose:** Pre-computed daily analytics aggregates for fast dashboard queries.
- **Key columns:** `id` (uuid PK), `organization_id` (uuid FK), `date` (date NOT NULL), `videos_processed` (int DEFAULT 0), `minutes_processed` (float DEFAULT 0), `decisions_approve` (int DEFAULT 0), `decisions_flag` (int DEFAULT 0), `decisions_restrict` (int DEFAULT 0), `decisions_remove` (int DEFAULT 0), `auto_moderated_count` (int DEFAULT 0), `human_reviewed_count` (int DEFAULT 0), `category_counts` (jsonb — {nudity: 12, violence: 8, ...}), `avg_processing_seconds` (float nullable), `ai_cost_usd` (float DEFAULT 0), `false_positive_count` (int DEFAULT 0), `false_negative_count` (int DEFAULT 0), `created_at` (timestamptz), `updated_at` (timestamptz).
- **Indexes:** (`organization_id`, `date` unique), `date`.

### audit_logs

- **Purpose:** Audit trail for sensitive actions (RBAC, compliance).
- **Key columns:** `id` (uuid PK), `organization_id` (uuid FK), `actor_id` (uuid FK -> users nullable), `action` (text NOT NULL — e.g., 'policy.created', 'member.invited', 'api_key.revoked'), `resource_type` (text), `resource_id` (uuid nullable), `details` (jsonb), `ip_address` (inet nullable), `user_agent` (text nullable), `created_at` (timestamptz).
- **Indexes:** `organization_id`, `actor_id`, `resource_type`, `action`, `created_at`.

### ai_decision_logs

- **Purpose:** Audit trail for every AI inference call (cost tracking, debugging, compliance).
- **Key columns:** `id` (uuid PK), `organization_id` (uuid FK), `video_id` (uuid FK -> videos), `stage` (text — 'yolo_detection', 'nsfw_classification', 'whisper_transcription', 'toxicity_classification', 'signal_fusion'), `model` (text — model name/version), `input_tokens` (int nullable), `output_tokens` (int nullable), `cost_usd` (float), `latency_ms` (int), `success` (boolean), `error` (text nullable), `metadata` (jsonb nullable — model-specific data), `created_at` (timestamptz).
- **Indexes:** `organization_id`, `video_id`, `stage`, `model`, `created_at`.

---

## Processing Jobs

### processing_jobs

- **Purpose:** Track async processing pipeline jobs (ingestion, visual, audio, fusion).
- **Key columns:** `id` (uuid PK), `organization_id` (uuid FK), `video_id` (uuid FK -> videos), `job_type` (enum: ingest, extract_frames, analyze_visual, analyze_audio, fuse_signals, deliver_webhook), `status` (enum: queued, running, completed, failed, cancelled), `worker_id` (text nullable — which worker picked it up), `attempt` (int DEFAULT 1), `max_attempts` (int DEFAULT 3), `error_message` (text nullable), `started_at` (timestamptz nullable), `completed_at` (timestamptz nullable), `created_at` (timestamptz).
- **Indexes:** `video_id`, `organization_id`, `job_type`, `status`, `created_at`.

---

## Enums (PostgreSQL)

```sql
CREATE TYPE plan_enum AS ENUM ('starter', 'pro', 'enterprise');
CREATE TYPE user_role_enum AS ENUM ('admin', 'moderator', 'lead', 'viewer');
CREATE TYPE video_source_enum AS ENUM ('upload', 'url', 's3');
CREATE TYPE video_status_enum AS ENUM ('pending', 'ingesting', 'extracting', 'analyzing_visual', 'analyzing_audio', 'fusing', 'decided', 'failed', 'cancelled');
CREATE TYPE video_priority_enum AS ENUM ('normal', 'high');
CREATE TYPE decision_action_enum AS ENUM ('approve', 'flag_for_review', 'restrict', 'remove');
CREATE TYPE policy_status_enum AS ENUM ('draft', 'active', 'archived');
CREATE TYPE review_severity_enum AS ENUM ('critical', 'high', 'medium', 'low');
CREATE TYPE review_status_enum AS ENUM ('pending', 'claimed', 'decided');
CREATE TYPE moderator_action_enum AS ENUM ('approve', 'restrict', 'remove', 'skip', 'reassign');
CREATE TYPE api_key_status_enum AS ENUM ('active', 'revoked');
CREATE TYPE webhook_status_enum AS ENUM ('active', 'paused', 'failed');
CREATE TYPE job_type_enum AS ENUM ('ingest', 'extract_frames', 'analyze_visual', 'analyze_audio', 'fuse_signals', 'deliver_webhook');
CREATE TYPE job_status_enum AS ENUM ('queued', 'running', 'completed', 'failed', 'cancelled');
```

---

## Row Level Security (RLS)

- Enable RLS on **all** tenant-scoped tables.
- Policy: `organization_id = current_setting('app.current_organization_id')::uuid` (set from JWT claims in backend middleware).
- `users`: Additional policy — users can only see members of their own org.
- `api_keys`: Admin-only read/write within org scope.
- `audit_logs`: Read-only for admins within org scope.
- `analytics_daily`: Read-only within org scope.
- `processing_jobs`: Internal use only — no direct user access, accessed via service layer.

---

## Relationships

```
organizations (1) ---< users (many)
organizations (1) ---< videos (many)
organizations (1) ---< moderation_policies (many)
organizations (1) ---< api_keys (many)
organizations (1) ---< webhook_endpoints (many)
organizations (1) ---< alert_configs (1)
organizations (1) ---< analytics_daily (many)

videos (1) ---< visual_analysis_results (many — one per frame)
videos (1) --- signal_fusion_results (1)
videos (1) --- audio_analysis_results (1)
videos (1) --- moderation_decisions (1)
videos (1) ---< review_queue_items (0..1)
videos (1) ---< moderator_actions (many)
videos (1) ---< processing_jobs (many)
videos (1) ---< ai_decision_logs (many)
videos (1) ---< webhook_deliveries (many)

moderation_policies (1) ---< moderation_decisions (many — via policy_id)
users (1) ---< moderation_decisions (many — via decided_by)
users (1) ---< moderator_actions (many — via moderator_id)
users (1) ---< audit_logs (many — via actor_id)

webhook_endpoints (1) ---< webhook_deliveries (many)
```

---

## References

- **PRD:** docs/PRD.md
- **Architecture:** docs/ARCHITECTURE.md
- **API:** docs/API_SPEC.md
- **Deployment:** docs/DEPLOYMENT.md
