-- =============================================================================
-- Migration: 20260322000001_create_enums.sql
-- Description: Create all custom PostgreSQL enums for VidSafe
-- Idempotent: Uses DO $$ blocks to guard against duplicate type creation
-- =============================================================================

-- Organization billing plan
DO $$ BEGIN
    CREATE TYPE plan_enum AS ENUM ('starter', 'pro', 'enterprise');
EXCEPTION
    WHEN duplicate_object THEN NULL;
END $$;

-- Dashboard user roles (RBAC)
DO $$ BEGIN
    CREATE TYPE user_role_enum AS ENUM ('admin', 'moderator', 'lead', 'viewer');
EXCEPTION
    WHEN duplicate_object THEN NULL;
END $$;

-- How a video was submitted
DO $$ BEGIN
    CREATE TYPE video_source_enum AS ENUM ('upload', 'url', 's3');
EXCEPTION
    WHEN duplicate_object THEN NULL;
END $$;

-- Pipeline lifecycle state for a video
DO $$ BEGIN
    CREATE TYPE video_status_enum AS ENUM (
        'pending',
        'ingesting',
        'extracting',
        'analyzing_visual',
        'analyzing_audio',
        'fusing',
        'decided',
        'failed',
        'cancelled'
    );
EXCEPTION
    WHEN duplicate_object THEN NULL;
END $$;

-- Processing priority queue tier
DO $$ BEGIN
    CREATE TYPE video_priority_enum AS ENUM ('normal', 'high');
EXCEPTION
    WHEN duplicate_object THEN NULL;
END $$;

-- Final moderation action taken on a video
DO $$ BEGIN
    CREATE TYPE decision_action_enum AS ENUM (
        'approve',
        'flag_for_review',
        'restrict',
        'remove'
    );
EXCEPTION
    WHEN duplicate_object THEN NULL;
END $$;

-- Lifecycle state of a moderation policy version
DO $$ BEGIN
    CREATE TYPE policy_status_enum AS ENUM ('draft', 'active', 'archived');
EXCEPTION
    WHEN duplicate_object THEN NULL;
END $$;

-- Severity tiers for review queue items
DO $$ BEGIN
    CREATE TYPE review_severity_enum AS ENUM ('critical', 'high', 'medium', 'low');
EXCEPTION
    WHEN duplicate_object THEN NULL;
END $$;

-- Workflow state of a review queue item
DO $$ BEGIN
    CREATE TYPE review_status_enum AS ENUM ('pending', 'claimed', 'decided');
EXCEPTION
    WHEN duplicate_object THEN NULL;
END $$;

-- Actions a human moderator can take on a review item
DO $$ BEGIN
    CREATE TYPE moderator_action_enum AS ENUM (
        'approve',
        'restrict',
        'remove',
        'skip',
        'reassign'
    );
EXCEPTION
    WHEN duplicate_object THEN NULL;
END $$;

-- API key lifecycle state
DO $$ BEGIN
    CREATE TYPE api_key_status_enum AS ENUM ('active', 'revoked');
EXCEPTION
    WHEN duplicate_object THEN NULL;
END $$;

-- Webhook endpoint health state
DO $$ BEGIN
    CREATE TYPE webhook_status_enum AS ENUM ('active', 'paused', 'failed');
EXCEPTION
    WHEN duplicate_object THEN NULL;
END $$;

-- Type of async processing job in the pipeline
DO $$ BEGIN
    CREATE TYPE job_type_enum AS ENUM (
        'ingest',
        'extract_frames',
        'analyze_visual',
        'analyze_audio',
        'fuse_signals',
        'deliver_webhook'
    );
EXCEPTION
    WHEN duplicate_object THEN NULL;
END $$;

-- Lifecycle state of a processing job
DO $$ BEGIN
    CREATE TYPE job_status_enum AS ENUM (
        'queued',
        'running',
        'completed',
        'failed',
        'cancelled'
    );
EXCEPTION
    WHEN duplicate_object THEN NULL;
END $$;
