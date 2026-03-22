-- =============================================================================
-- Migration: 20260322000003_create_analysis_tables.sql
-- Description: ML pipeline output tables — visual, audio, fusion, decisions
-- Depends on: 20260322000002_create_core_tables.sql
-- =============================================================================

-- ---------------------------------------------------------------------------
-- visual_analysis_results
-- One row per analyzed frame. At 5 FPS for a 2-minute video = ~600 rows.
-- Inserted in bulk after the visual worker completes a batch.
-- ---------------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS visual_analysis_results (
    id                  UUID        PRIMARY KEY DEFAULT gen_random_uuid(),
    organization_id     UUID        NOT NULL REFERENCES organizations(id) ON DELETE CASCADE,
    video_id            UUID        NOT NULL REFERENCES videos(id) ON DELETE CASCADE,

    -- Frame position
    frame_index         INT         NOT NULL,
    timestamp_ms        INT         NOT NULL,  -- milliseconds from video start

    -- S3 path to the extracted frame PNG (kept as evidence)
    frame_s3_key        TEXT,

    -- Array of {label, confidence, bbox: [x1,y1,x2,y2], category} objects
    detections          JSONB       NOT NULL DEFAULT '[]',

    -- Scalar scores (redundant from detections but indexed for fast filtering)
    nsfw_score          FLOAT       NOT NULL DEFAULT 0.0,
    face_count          INT         NOT NULL DEFAULT 0,

    -- Text found by OCR inside the frame (PaddleOCR output)
    ocr_text            TEXT[],

    -- High-level scene label (e.g. 'outdoor', 'indoor', 'graphic_violence')
    scene_category      TEXT,

    -- Model versions used for this frame, e.g. {"yolo": "v8n", "nsfw": "v1.2"}
    model_versions      JSONB       NOT NULL DEFAULT '{}',

    created_at          TIMESTAMPTZ NOT NULL DEFAULT NOW(),

    CONSTRAINT visual_frame_index_non_negative  CHECK (frame_index >= 0),
    CONSTRAINT visual_timestamp_non_negative    CHECK (timestamp_ms >= 0),
    CONSTRAINT visual_nsfw_score_range          CHECK (nsfw_score BETWEEN 0.0 AND 1.0),
    CONSTRAINT visual_face_count_non_negative   CHECK (face_count >= 0)
);

COMMENT ON TABLE  visual_analysis_results                IS 'Per-frame output from the CV pipeline (YOLO + NSFW + MediaPipe + OCR). Bulk-inserted; partitioning recommended at scale.';
COMMENT ON COLUMN visual_analysis_results.detections     IS 'Array of detection objects: [{label, confidence, bbox, category}]. Raw YOLO output stored as-is.';
COMMENT ON COLUMN visual_analysis_results.nsfw_score     IS 'Aggregated NSFW probability for this frame (0.0 = safe, 1.0 = explicit).';
COMMENT ON COLUMN visual_analysis_results.model_versions IS 'Snapshot of model versions used: preserves reproducibility for audit and reprocessing.';

-- ---------------------------------------------------------------------------
-- audio_analysis_results
-- One row per video. Whisper transcription + Haiku toxicity classification.
-- ---------------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS audio_analysis_results (
    id                      UUID        PRIMARY KEY DEFAULT gen_random_uuid(),
    organization_id         UUID        NOT NULL REFERENCES organizations(id) ON DELETE CASCADE,
    video_id                UUID        NOT NULL REFERENCES videos(id) ON DELETE CASCADE,

    -- Whisper output
    transcript              TEXT,
    language                TEXT,       -- ISO 639-1 language code

    -- Toxicity scores
    overall_toxicity        FLOAT       NOT NULL DEFAULT 0.0,
    profanity_count         INT         NOT NULL DEFAULT 0,

    -- Array of {start_ms, end_ms, text, score, categories} for toxic segments
    toxicity_segments       JSONB       NOT NULL DEFAULT '[]',

    -- Model and cost tracking
    whisper_model           TEXT,       -- e.g. 'whisper-1'
    whisper_cost_usd        FLOAT       NOT NULL DEFAULT 0.0,
    toxicity_model          TEXT,       -- e.g. 'claude-haiku-3'
    toxicity_cost_usd       FLOAT       NOT NULL DEFAULT 0.0,
    processing_time_ms      INT,

    created_at              TIMESTAMPTZ NOT NULL DEFAULT NOW(),

    -- Exactly one audio result per video
    CONSTRAINT audio_video_unique UNIQUE (video_id),

    CONSTRAINT audio_toxicity_range     CHECK (overall_toxicity BETWEEN 0.0 AND 1.0),
    CONSTRAINT audio_profanity_count_nn CHECK (profanity_count >= 0),
    CONSTRAINT audio_whisper_cost_nn    CHECK (whisper_cost_usd >= 0.0),
    CONSTRAINT audio_toxicity_cost_nn   CHECK (toxicity_cost_usd >= 0.0)
);

COMMENT ON TABLE  audio_analysis_results                    IS 'Per-video audio pipeline output. One row per video.';
COMMENT ON COLUMN audio_analysis_results.toxicity_segments  IS 'Toxic spans with timestamps: [{start_ms, end_ms, text, score, categories:[hate_speech, profanity, ...]}].';
COMMENT ON COLUMN audio_analysis_results.whisper_cost_usd   IS 'USD cost of the Whisper API call for this video (used for daily cost aggregation).';
COMMENT ON COLUMN audio_analysis_results.toxicity_cost_usd  IS 'USD cost of the Haiku toxicity classification call.';

-- ---------------------------------------------------------------------------
-- signal_fusion_results
-- Combined visual + audio scores before policy threshold application.
-- One row per video, written by the fusion worker.
-- ---------------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS signal_fusion_results (
    id                      UUID        PRIMARY KEY DEFAULT gen_random_uuid(),
    organization_id         UUID        NOT NULL REFERENCES organizations(id) ON DELETE CASCADE,
    video_id                UUID        NOT NULL REFERENCES videos(id) ON DELETE CASCADE,

    -- Maximum score per visual category across all frames
    -- e.g. {"nudity": 0.85, "violence": 0.72, "weapons": 0.0}
    visual_max_scores       JSONB       NOT NULL DEFAULT '{}',

    -- Aggregated audio category scores
    -- e.g. {"toxicity": 0.65, "hate_speech": 0.91, "profanity": 0.3}
    audio_scores            JSONB       NOT NULL DEFAULT '{}',

    -- Final merged scores used for policy evaluation
    combined_scores         JSONB       NOT NULL DEFAULT '{}',

    combined_confidence     FLOAT       NOT NULL,
    flagged_categories      TEXT[]      NOT NULL DEFAULT '{}',

    -- Algorithm name for reproducibility — default is max-of-signals
    fusion_algorithm        TEXT        NOT NULL DEFAULT 'max_signal',

    created_at              TIMESTAMPTZ NOT NULL DEFAULT NOW(),

    CONSTRAINT fusion_video_unique          UNIQUE (video_id),
    CONSTRAINT fusion_confidence_range      CHECK (combined_confidence BETWEEN 0.0 AND 1.0)
);

COMMENT ON TABLE  signal_fusion_results                     IS 'Merged visual + audio scores per video. Input to the policy engine. One row per video.';
COMMENT ON COLUMN signal_fusion_results.visual_max_scores   IS 'Max score per category across all analyzed frames.';
COMMENT ON COLUMN signal_fusion_results.combined_scores     IS 'Final scores fed into policy threshold evaluation.';
COMMENT ON COLUMN signal_fusion_results.fusion_algorithm    IS 'Algorithm tag — allows A/B testing different fusion strategies.';

-- ---------------------------------------------------------------------------
-- moderation_decisions
-- Final per-video decision (auto or human). One row per video.
-- Written after policy engine runs or moderator submits a decision.
-- ---------------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS moderation_decisions (
    id                  UUID                    PRIMARY KEY DEFAULT gen_random_uuid(),
    organization_id     UUID                    NOT NULL REFERENCES organizations(id) ON DELETE CASCADE,
    video_id            UUID                    NOT NULL REFERENCES videos(id) ON DELETE CASCADE,

    action              decision_action_enum    NOT NULL,
    confidence          FLOAT                   NOT NULL,   -- 0.0-1.0 combined confidence

    -- True when the policy engine decided without human intervention
    auto_moderated      BOOLEAN                 NOT NULL DEFAULT TRUE,

    -- Categories that triggered this decision
    categories          TEXT[]                  NOT NULL DEFAULT '{}',

    -- Human-readable explanation (generated by policy engine or typed by moderator)
    reasoning           TEXT,

    -- Which policy version made this decision (nullable for legacy / manual)
    -- FK to moderation_policies added in migration 20260322000004 (after that table exists)
    policy_id           UUID,
    policy_version      INT,

    -- Which user made the decision (null when auto-moderated)
    decided_by          UUID                    REFERENCES users(id) ON DELETE SET NULL,
    decided_at          TIMESTAMPTZ             NOT NULL DEFAULT NOW(),

    created_at          TIMESTAMPTZ             NOT NULL DEFAULT NOW(),
    updated_at          TIMESTAMPTZ             NOT NULL DEFAULT NOW(),

    -- One decision per video
    CONSTRAINT decisions_video_unique   UNIQUE (video_id),
    CONSTRAINT decisions_confidence_range CHECK (confidence BETWEEN 0.0 AND 1.0)
);

COMMENT ON TABLE  moderation_decisions              IS 'Final moderation outcome per video. Written by policy engine (auto) or moderator (manual). One row per video.';
COMMENT ON COLUMN moderation_decisions.confidence   IS 'Confidence of the decision: 1.0 = highly certain, lower = borderline (triggers human review).';
COMMENT ON COLUMN moderation_decisions.auto_moderated IS 'FALSE when a human moderator explicitly overrode or made the decision.';
COMMENT ON COLUMN moderation_decisions.policy_id    IS 'FK to the policy version that produced this decision. NULL for manually-created decisions.';

-- updated_at triggers
DO $$ BEGIN
    CREATE TRIGGER moderation_decisions_updated_at
        BEFORE UPDATE ON moderation_decisions
        FOR EACH ROW EXECUTE FUNCTION set_updated_at();
EXCEPTION WHEN duplicate_object THEN NULL;
END $$;
