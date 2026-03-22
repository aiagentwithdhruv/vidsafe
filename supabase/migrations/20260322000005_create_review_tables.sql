-- =============================================================================
-- Migration: 20260322000005_create_review_tables.sql
-- Description: Human review workflow — queue items and moderator action audit
-- Depends on: 20260322000002_create_core_tables.sql
-- =============================================================================

-- ---------------------------------------------------------------------------
-- review_queue_items
-- Videos that need human review (confidence below auto-moderate threshold
-- or policy explicitly set to always-review for a category).
-- ---------------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS review_queue_items (
    id              UUID                    PRIMARY KEY DEFAULT gen_random_uuid(),
    organization_id UUID                    NOT NULL REFERENCES organizations(id) ON DELETE CASCADE,
    video_id        UUID                    NOT NULL REFERENCES videos(id) ON DELETE CASCADE,

    -- Severity tier derived from fusion scores and category type
    severity        review_severity_enum    NOT NULL,

    -- Which categories triggered this review item
    categories      TEXT[]                  NOT NULL DEFAULT '{}',

    -- Fusion confidence at time of queue insertion
    confidence      FLOAT                   NOT NULL,

    -- Workflow state
    status          review_status_enum      NOT NULL DEFAULT 'pending',

    -- The moderator who picked this item up (set atomically on claim)
    claimed_by      UUID                    REFERENCES users(id) ON DELETE SET NULL,
    claimed_at      TIMESTAMPTZ,

    -- Computed score used to sort the queue: higher = review sooner
    -- Derived from severity (critical=4, high=3, medium=2, low=1) + wait time bonus
    priority_score  FLOAT                   NOT NULL DEFAULT 0.0,

    created_at      TIMESTAMPTZ             NOT NULL DEFAULT NOW(),
    updated_at      TIMESTAMPTZ             NOT NULL DEFAULT NOW(),

    CONSTRAINT review_confidence_range CHECK (confidence BETWEEN 0.0 AND 1.0),
    CONSTRAINT review_claimed_consistency CHECK (
        (status = 'claimed' AND claimed_by IS NOT NULL AND claimed_at IS NOT NULL)
        OR (status != 'claimed')
    )
);

COMMENT ON TABLE  review_queue_items                IS 'Human review backlog. Items added by policy engine when confidence < auto_moderate_confidence threshold.';
COMMENT ON COLUMN review_queue_items.severity       IS 'Derived from the highest-scoring category. Drives default sort order in the dashboard queue.';
COMMENT ON COLUMN review_queue_items.priority_score IS 'Float sort key updated by a background job — combines severity weight and time-in-queue decay.';
COMMENT ON COLUMN review_queue_items.claimed_by     IS 'Set atomically using SELECT ... FOR UPDATE SKIP LOCKED to prevent two moderators claiming the same item.';

-- updated_at trigger
DO $$ BEGIN
    CREATE TRIGGER review_queue_items_updated_at
        BEFORE UPDATE ON review_queue_items
        FOR EACH ROW EXECUTE FUNCTION set_updated_at();
EXCEPTION WHEN duplicate_object THEN NULL;
END $$;

-- ---------------------------------------------------------------------------
-- moderator_actions
-- Immutable audit trail — one row per moderator action taken.
-- Never updated or deleted.
-- ---------------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS moderator_actions (
    id                  UUID                    PRIMARY KEY DEFAULT gen_random_uuid(),
    organization_id     UUID                    NOT NULL REFERENCES organizations(id) ON DELETE CASCADE,
    video_id            UUID                    NOT NULL REFERENCES videos(id) ON DELETE CASCADE,

    -- The review queue item this action resolves (null for bulk/direct actions)
    review_item_id      UUID                    REFERENCES review_queue_items(id) ON DELETE SET NULL,

    moderator_id        UUID                    NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    action              moderator_action_enum   NOT NULL,

    -- Free-text reasoning (required for restrict/remove, optional for approve)
    reasoning           TEXT,

    -- If moderator overrides the AI-detected categories
    categories_override TEXT[],

    -- How long the moderator spent reviewing this item (for performance metrics)
    time_spent_seconds  INT,

    -- Immutable — no updated_at
    created_at          TIMESTAMPTZ             NOT NULL DEFAULT NOW(),

    CONSTRAINT moderator_time_spent_positive CHECK (time_spent_seconds IS NULL OR time_spent_seconds >= 0)
);

COMMENT ON TABLE  moderator_actions                         IS 'Append-only audit log of every moderator action. Never updated or deleted; used for compliance and performance reporting.';
COMMENT ON COLUMN moderator_actions.categories_override     IS 'When moderator changes the AI-detected categories (e.g. false positive correction).';
COMMENT ON COLUMN moderator_actions.time_spent_seconds      IS 'Review time in seconds. Used to compute avg review time per moderator in analytics.';
