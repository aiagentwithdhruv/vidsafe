# Product Requirements Document — VidSafe

## Product Name
VidSafe — AI Video Intelligence & Content Moderation Platform

## Problem
Online platforms process billions of hours of video daily. Manual content moderation costs $1-3 per video minute reviewed, with human moderators burning out after 4-6 hours of exposure to harmful content. A platform with 10M daily video uploads spending even 30 seconds of human review per video burns $5M+/month on moderation alone. Meanwhile, harmful content that slips through costs platforms $50K-500K per incident in fines (EU DSA), advertiser pullouts, and brand damage.

Current solutions are fragmented: separate tools for video analysis, audio transcription, toxicity detection, and object recognition — each with its own API, billing, and integration overhead. Platforms need a unified, real-time moderation pipeline that catches harmful content in video frames, audio speech, and on-screen text simultaneously, at <$0.01 per video minute.

## Core Users

| User | Role |
|------|------|
| Content Moderator | Reviews flagged content, makes final moderation decisions, handles appeals |
| Platform Admin | Configures moderation policies, manages teams, sets sensitivity thresholds |
| Trust & Safety Lead | Monitors moderation analytics, tunes policies, manages escalation workflows |
| API Developer | Integrates VidSafe moderation into their platform via REST API |
| Content Creator | Views moderation status of their uploads, submits appeals |

## Core Modules (15 Feature Areas)

### 1. Video Ingestion Pipeline
- Video upload via REST API (MP4, WebM, MOV, AVI up to 5GB)
- URL-based ingestion (pull from S3, GCS, CDN, or public URL)
- Real-time stream ingestion via Kafka consumer (RTMP/HLS → frame extraction)
- Configurable frame extraction rate (1-30 FPS for analysis)
- Automatic codec detection and transcoding (FFmpeg)
- Chunked upload support for large files
- Webhook callback on ingestion complete

### 2. Visual Content Analysis (Computer Vision)
- Object detection (YOLO v8) — weapons, drugs, nudity, violence indicators
- Scene classification — indoor/outdoor, context-aware content rating
- Face detection and counting (MediaPipe) — crowd density, identity verification
- Text-in-video extraction (OCR via PaddleOCR) — detect overlay text, memes, watermarks
- NSFW content detection (binary classifier + severity scoring 0.0-1.0)
- Brand/logo detection — unauthorized use, trademark violations
- Gore/violence detection — frame-level severity classification
- **Models:** YOLO v8 (local GPU or Replicate), CLIP (zero-shot classification), custom fine-tuned classifiers

### 3. Audio Intelligence
- Speech-to-text transcription (OpenAI Whisper API)
- Toxicity detection on transcribed text (Perspective API or Haiku classifier)
- Hate speech detection with category breakdown (race, gender, religion, etc.)
- Profanity detection with configurable severity levels
- Language detection (multi-language support)
- Audio event detection — gunshots, screams, explosions (post-MVP)
- Speaker diarization — who said what (post-MVP)
- **Cost:** Whisper API ~$0.006/min, Haiku toxicity ~$0.001/call

### 4. Content Moderation Engine
- Multi-signal fusion — combine visual + audio + text signals into unified decision
- Configurable moderation policies (per-tenant sensitivity thresholds)
- Decision types: approve, flag_for_review, restrict, remove
- Confidence scoring (0.0-1.0) per signal and combined
- Auto-moderation for high-confidence decisions (>0.95)
- Human review queue for borderline cases (0.5-0.95 confidence)
- Appeal workflow — creators can dispute decisions
- Moderation decision audit trail (every decision logged with reasoning)

### 5. Real-Time Processing Pipeline
- Kafka-based stream processing for live video feeds
- Frame-by-frame analysis with configurable sampling rate
- Sub-5-second latency for live stream moderation alerts
- Parallel processing — visual + audio analysis run concurrently
- Priority queuing — live streams prioritized over uploaded videos
- Backpressure handling — graceful degradation under load
- Dead letter queue for failed processing jobs

### 6. Moderation Dashboard (Web UI)
- Review queue — flagged content with visual + audio evidence
- Side-by-side view: original frame + detected objects + transcribed audio
- One-click moderation actions (approve, restrict, remove)
- Bulk moderation for batch review
- Filter by severity, category, date, content type
- Keyboard shortcuts for fast moderation workflow
- Content creator appeal management interface

### 7. Analytics & Reporting
- Moderation volume metrics (processed, flagged, approved, removed per hour/day)
- Category breakdown (nudity, violence, hate speech, spam distribution)
- False positive/negative tracking
- Moderator productivity metrics (reviews/hour, accuracy)
- Trend analysis — emerging content patterns
- Exportable reports (CSV, PDF)
- Cost tracking — AI inference cost per video, per tenant

### 8. Policy Management
- Configurable moderation policies per tenant/organization
- Category-specific thresholds (e.g., nudity=0.8, violence=0.6, hate_speech=0.7)
- Custom keyword blocklists and allowlists
- Geo-specific policies (different rules per region)
- Policy versioning — track which policy version made each decision
- Policy testing — dry-run new policies against historical data
- **Implementation:** Deterministic policy engine (no LLM) for consistency

### 9. Alerting & Notifications
- Real-time Slack/webhook alerts for critical content (CSAM, terrorism, self-harm)
- Email digest — daily moderation summary
- Escalation alerts when queue exceeds threshold
- SLA breach notifications (review time exceeded)
- Configurable alert channels per severity level

### 10. API & Integrations
- REST API for video submission and result retrieval
- Webhook callbacks for async moderation results
- Batch API for bulk video processing
- SDK (Python, Node.js) — post-MVP
- Pre-built integrations: YouTube API, Twitch, Discord — post-MVP
- Rate limiting per API key/tenant

### 11. Multi-Tenant Management
- Organization isolation (data, policies, billing)
- Role-based access control (admin, moderator, viewer, api_user)
- API key management per organization
- Usage quotas and billing per tenant
- White-label option — post-MVP

### 12. Content Creator Portal
- Upload status tracking (processing → analyzed → decision)
- View moderation decisions with explanations
- Submit appeal with additional context
- Content guidelines and policy documentation
- Upload history and analytics

### 13. AI Decision Explainability
- Per-decision reasoning (which signals triggered, confidence per signal)
- Visual evidence — bounding boxes on flagged frames
- Audio evidence — timestamped transcript with flagged segments
- Decision tree visualization for policy-based decisions
- Exportable decision reports for compliance

### 14. Compliance & Audit
- Full audit trail for every moderation decision
- GDPR-compliant data retention and deletion
- EU Digital Services Act (DSA) reporting
- Content retention policies (configurable per tenant)
- Moderator action logging (who reviewed, when, what decision)

### 15. Model Management — Post-MVP
- Model versioning and A/B testing
- Custom model training per tenant (fine-tune on their content)
- Model performance monitoring (accuracy, drift detection)
- Automated retraining pipeline
- Model registry with deployment management

## MVP Scope

### INCLUDE in MVP (Phase 1)

1. **Video Ingestion** — Upload via API + URL pull + S3 integration, frame extraction (FFmpeg)
2. **Visual Analysis** — YOLO v8 object detection, NSFW detection, face detection (MediaPipe), OCR
3. **Audio Analysis** — Whisper transcription, Haiku toxicity classification, profanity detection
4. **Moderation Engine** — Multi-signal fusion, configurable thresholds, auto-moderation + human review queue
5. **Moderation Dashboard** — Review queue, side-by-side evidence view, one-click actions, filters
6. **Analytics** — Volume metrics, category breakdown, cost tracking, basic reporting
7. **Policy Management** — Per-tenant thresholds, keyword blocklists, policy versioning
8. **Alerting** — Slack/webhook for critical content, email digest
9. **Auth & RBAC** — Supabase Auth, roles (admin, moderator, viewer, api_user)
10. **Multi-Tenant** — Organization isolation, API keys, usage tracking
11. **REST API** — Video submit, status polling, result retrieval, webhook callbacks

### EXCLUDE from MVP (Post-launch)

- Real-time Kafka stream processing (live video moderation)
- Audio event detection (gunshots, screams)
- Speaker diarization
- Brand/logo detection
- Geo-specific policies
- SDK (Python, Node.js)
- Pre-built platform integrations (YouTube, Twitch, Discord)
- Custom model training per tenant
- Model A/B testing and automated retraining
- White-label
- Content creator portal (appeals, upload history)
- Video support (WebRTC preview)

## User Flows

### 1. Platform submits video for moderation
```
Developer calls POST /api/v1/videos with file or URL
  -> Video ingested, stored in S3, job created (status: processing)
  -> FFmpeg extracts frames at configured FPS
  -> Parallel pipeline: Visual analysis (YOLO + NSFW + face + OCR) + Audio (Whisper + toxicity)
  -> Moderation engine fuses signals, applies tenant policy
  -> Decision: approve / flag_for_review / restrict / remove
  -> If auto-moderate (confidence > 0.95): decision applied, webhook fired
  -> If borderline: added to human review queue
  -> Developer receives webhook with decision + evidence
```

### 2. Moderator reviews flagged content
```
Moderator opens dashboard -> Sees review queue sorted by severity
  -> Clicks video item -> Side-by-side: flagged frames + transcript + scores
  -> Reviews visual evidence (bounding boxes on detected objects)
  -> Reviews audio evidence (timestamped flagged speech segments)
  -> Makes decision: approve / restrict / remove
  -> Decision logged with moderator ID, timestamp, reasoning
  -> Webhook fired to platform with final decision
```

### 3. Admin configures moderation policy
```
Admin opens Settings -> Policy Management
  -> Creates/edits policy: sets thresholds per category
     (nudity: 0.8, violence: 0.6, hate_speech: 0.7, spam: 0.9)
  -> Adds keyword blocklist for custom terms
  -> Enables auto-moderation for confidence > 0.95
  -> Saves as new policy version
  -> Optionally dry-runs against recent videos to preview impact
  -> Activates policy -> All new videos processed with updated rules
```

### 4. Trust & Safety lead monitors trends
```
Lead opens Analytics Dashboard
  -> Views moderation volume over past 7 days
  -> Notices spike in hate speech detections (+40% week-over-week)
  -> Drills into category -> Sees specific keywords/phrases driving spike
  -> Checks false positive rate (reviews moderator overrides)
  -> Adjusts hate speech threshold from 0.7 to 0.65
  -> Exports report for stakeholder review
```

### 5. API developer integrates VidSafe
```
Developer creates account -> Gets API key from dashboard
  -> Reads API docs -> Tests with POST /api/v1/videos (sample video)
  -> Configures webhook URL for async results
  -> Receives webhook payload: decision, confidence, flagged_categories, evidence_urls
  -> Integrates into their platform's upload pipeline
  -> Monitors usage via GET /api/v1/analytics/usage
```

## Milestones

| Phase | What | Target |
|-------|------|--------|
| v0.1 | Video upload + frame extraction + YOLO object detection + basic dashboard | Week 2 |
| v0.2 | Audio transcription (Whisper) + toxicity scoring + multi-signal fusion | Week 4 |
| v0.3 | Moderation engine (policies, auto-moderation, review queue) + RBAC | Week 6 |
| v0.4 | Analytics dashboard + alerting (Slack/webhook) + API polish | Week 8 |
| v0.5 | Multi-tenant + API keys + usage billing + policy management | Week 10 |
| v1.0 | Production hardening, Docker, AWS deploy, first customer | Week 12 |

## Pricing

| Package | Price | Includes |
|---------|-------|----------|
| Starter | $500/mo | 10K video minutes/mo, 2 moderator seats, REST API, email alerts |
| Pro | $2K/mo | 100K video minutes/mo, 10 moderator seats, Slack alerts, analytics, priority queue |
| Enterprise | $5K+ setup + $3K/mo | Unlimited minutes, custom policies, SLA, dedicated support, webhook integrations |

**Cost structure:** ~$0.008-0.015 per video minute (Whisper $0.006 + YOLO inference $0.001-0.003 + Haiku toxicity $0.001 + S3/compute $0.002-0.005). At Pro tier margins are 70-85%.

## Success Criteria

- Process 1,000 video minutes/hour with <30s average latency per minute of video
- Auto-moderate >60% of videos (high-confidence decisions) without human review
- False positive rate <5% (safe content flagged as harmful)
- False negative rate <2% (harmful content missed)
- Moderator throughput >30 reviews/hour using dashboard
- Zero data leakage between tenants
- 99.9% API uptime
- AI inference cost <$0.02 per video minute

---

## Product Development Lifecycle

### Tech Stack

| Layer | Choice | Why |
|-------|--------|-----|
| Backend | FastAPI + async workers | ML-friendly, async video processing |
| Frontend | Next.js 14+ + TypeScript + Tailwind | SSR, fast dashboard UI |
| Database | Supabase (PostgreSQL + pgvector) | Free tier, RLS, multi-tenant |
| Cache/Queue | Redis | Job queues, result caching, rate limiting |
| Video Processing | FFmpeg | Frame extraction, transcoding |
| Object Detection | YOLO v8 (Ultralytics) | Fast, accurate, open-source |
| Face Detection | MediaPipe | Lightweight, real-time capable |
| OCR | PaddleOCR | Multi-language text extraction |
| Speech-to-Text | OpenAI Whisper API | Best accuracy, 99 languages |
| Toxicity | Claude Haiku / Perspective API | Cost-optimized classification |
| Reasoning | GPT-4o | Complex moderation decisions |
| Storage | AWS S3 | Video files, frame snapshots |
| Streaming | Kafka (post-MVP) | Real-time video stream processing |
| Deployment | Docker + AWS ECS Fargate | Scalable containerized deployment |
| Monitoring | Sentry + structured logging | Error tracking, AI audit |

### Third Party Services

| Service | Purpose | Cost (Startup Tier) |
|---------|---------|-------------------|
| OpenAI Whisper API | Speech-to-text | ~$0.006/min |
| Claude Haiku | Toxicity classification | ~$0.001/call |
| GPT-4o | Complex moderation reasoning | ~$0.01-0.02/call |
| Supabase | Database + Auth | Free tier -> $25/mo |
| AWS S3 | Video & frame storage | ~$0.023/GB |
| AWS ECS Fargate | Backend compute | ~$50-200/mo |
| Sentry | Error tracking | Free tier |
| Vercel | Frontend hosting | Free tier |

### Sprint-Wise Delivery Plan

| Sprint | Duration | Focus | Deliverables |
|--------|----------|-------|-------------|
| **1** | Week 1-2 | Scaffold + Ingestion + CV | Project setup, Docker, DB schema, video upload API, FFmpeg frame extraction, YOLO detection |
| **2** | Week 3-4 | Audio + Fusion + Dashboard shell | Whisper transcription, Haiku toxicity, multi-signal fusion, basic Next.js dashboard |
| **3** | Week 5-6 | Moderation Engine + RBAC | Policy engine, auto-moderation, review queue, Supabase Auth, role-based access |
| **4** | Week 7-8 | Dashboard + Analytics + Alerts | Review queue UI, side-by-side evidence, analytics charts, Slack/webhook alerts |
| **5** | Week 9-10 | Multi-Tenant + API + Policy Mgmt | Org isolation, API keys, usage quotas, policy CRUD, keyword blocklists |
| **6** | Week 11-12 | Testing + Hardening + Deploy | E2E tests, Docker prod build, AWS ECS deploy, monitoring, first customer |

---

## References

- Architecture: `docs/ARCHITECTURE.md`
- API Spec: `docs/API_SPEC.md`
- DB Schema: `docs/DB_SCHEMA.md`
- Deployment: `docs/DEPLOYMENT.md`
