# Architecture: VidSafe — AI Video Intelligence & Content Moderation

## Purpose

This document describes the high-level architecture for VidSafe. It aligns with the tech stack (Next.js, FastAPI, Supabase, Redis, OpenAI, YOLO, FFmpeg, AWS) and the feature set in docs/PRD.md. Implementation must place components in the correct layers described here.

---

## High-Level View

```
+-----------------------------------------------------------------------------+
|  Clients: Moderation Dashboard (web), Content Creator Portal (web),          |
|           API Consumers (REST), Webhook Subscribers                          |
+-----------------------------------------------------------------------------+
                                      |
                                      v
+-----------------------------------------------------------------------------+
|  API Gateway / Load Balancer (AWS ALB)                                       |
+-----------------------------------------------------------------------------+
                                      |
         +----------------------------+----------------------------+
         v                            v                            v
+-----------------+         +-----------------+         +-----------------+
|  Next.js App    |         |  FastAPI Backend |         |  Webhook        |
|  Dashboard +    |         |  (REST API)     |         |  Receiver       |
|  Creator Portal |         |                 |         |  (inbound)      |
+---------+-------+         +--------+--------+         +--------+--------+
          |                          |                            |
          |                          |    +-----------------------+
          |                          v    v
          |                 +---------------------------------------------+
          |                 |  Services Layer                               |
          |                 |  (Video, Analysis, Moderation, Policy,        |
          |                 |   Analytics, Notification, Auth)              |
          |                 +---------------------------------------------+
          |                                    |
          |                          +---------+---------+
          |                          v                   v
          |                 +-----------------+  +-----------------+
          |                 |  Repositories   |  |  ML Pipeline    |
          |                 |  (Supabase)     |  |  (CV + Audio)   |
          |                 +-----------------+  +-----------------+
          |                          |                   |
          v                          v                   v
+-----------------+         +-----------------+  +-----------------+
|  Supabase       |         |  Redis          |  |  External:      |
|  (PostgreSQL +  |         |  (cache, queue, |  |  OpenAI Whisper, |
|   Auth, RLS)    |         |   rate limit)   |  |  Haiku/GPT-4o,  |
+-----------------+         +-----------------+  |  AWS S3, Slack  |
                                                 +-----------------+
```

---

## Component Roles

### Interfaces

- **Moderation Dashboard (web):** Served by Next.js; moderators and admins; review queue, analytics, policy management, team management. Routes under `/dashboard/*` with RBAC.
- **Content Creator Portal (web):** Served by Next.js; content creators; upload status, moderation decisions, appeals. Routes under `/portal/*`. Post-MVP.
- **REST API:** FastAPI; consumed by external platforms via API keys; video submission, status polling, result retrieval.
- **Webhook Subscribers:** Outbound HTTP POST to platform URLs when moderation decisions are made.

### Frontend — Web (Next.js + TypeScript)

- **Responsibilities:** Dashboard for moderators (review queue, evidence viewer, bulk actions), admin panel (policies, teams, analytics), content creator portal (upload status, appeals).
- **Communication:** REST to FastAPI for all data; optional WebSocket for real-time queue updates.
- **Layers:** `app/`, `components/`, `hooks/`, `lib/`, `services/`, `types/`.

### Backend (Python + FastAPI)

- **Responsibilities:** REST API for video ingestion, moderation results, policy management, analytics; async video processing pipeline; ML inference orchestration; webhook delivery; multi-tenant auth.
- **Layers:**
  - **Routes:** HTTP entrypoints; thin, validation and dependency injection only.
  - **Services:** Video ingestion, visual analysis, audio analysis, moderation engine, policy engine, analytics, notifications.
  - **Repositories:** Supabase (PostgreSQL) access; all DB access through this layer.
  - **ML Pipeline:** Frame extraction (FFmpeg), YOLO inference, MediaPipe face detection, PaddleOCR, Whisper transcription, toxicity classification.
  - **Workers:** Async jobs for video processing, frame analysis, audio transcription, webhook delivery.
  - **Core:** Config, security, logging, middleware.

### Data Stores

- **Supabase (PostgreSQL):** Source of truth for videos, moderation results, policies, users, organizations, audit logs, analytics aggregates.
- **Redis:** Job queue (video processing pipeline), result caching (moderation decisions), rate limiting (API keys), real-time counters (processing stats).
- **AWS S3:** Video files (original uploads), extracted frames (evidence snapshots), transcription artifacts. Metadata in Supabase; files referenced by URL.

### External Services

- **OpenAI Whisper:** Speech-to-text transcription for audio track analysis.
- **Claude Haiku:** Cost-optimized toxicity/hate speech classification on transcribed text.
- **GPT-4o:** Complex moderation reasoning for borderline cases (post-MVP escalation).
- **AWS S3:** Object storage for video files and extracted frames.
- **Slack:** Webhook alerts for critical content detections.

---

## ML Pipeline Architecture

### Video Processing Pipeline (Core Flow)

```
Video Upload/URL
       |
       v
+------------------+
| Ingestion Worker |  <- FFmpeg: extract audio + frames at N FPS
+--------+---------+
         |
    +----+----+
    |         |
    v         v
+--------+ +--------+
| Visual | | Audio  |   <- Parallel processing
| Worker | | Worker |
+--------+ +--------+
    |         |
    |         +-> Whisper API -> Transcript
    |         +-> Haiku -> Toxicity scores per segment
    |
    +-> YOLO v8 -> Object detections (weapons, nudity, violence)
    +-> NSFW Classifier -> Safety score (0.0-1.0)
    +-> MediaPipe -> Face count + locations
    +-> PaddleOCR -> Text-in-video extraction
    |         |
    v         v
+------------------+
| Signal Fusion    |  <- Combine all signals into unified assessment
+--------+---------+
         |
         v
+------------------+
| Policy Engine    |  <- Apply tenant-specific thresholds
+--------+---------+
         |
    +----+----+
    |         |
    v         v
  Auto      Human
  Decide    Review
  (>0.95)   Queue
    |         |
    v         v
+------------------+
| Decision Store   |  <- Log decision + evidence + reasoning
+--------+---------+
         |
         v
+------------------+
| Webhook Delivery |  <- Notify platform of decision
+------------------+
```

### Model Details

| Model | Purpose | Runs Where | Cost per Call | Latency |
|-------|---------|-----------|---------------|---------|
| YOLO v8 (nano/small) | Object detection | Local GPU or Replicate | $0.001-0.003/frame | 20-50ms |
| NSFW Classifier | Safety scoring | Local GPU | $0.001/frame | 10-20ms |
| MediaPipe | Face detection | Local CPU | Free (open-source) | 5-15ms |
| PaddleOCR | Text extraction | Local CPU/GPU | Free (open-source) | 30-100ms |
| OpenAI Whisper | Speech-to-text | OpenAI API | $0.006/min | 2-10s/min |
| Claude Haiku | Toxicity classification | Anthropic API | $0.001/call | 200-500ms |
| GPT-4o | Complex reasoning | OpenAI API | $0.01-0.02/call | 1-3s |

### Cost per Video Minute (MVP)

```
Frame extraction (FFmpeg):     ~$0.001 (compute)
Visual analysis (5 FPS):
  YOLO (5 frames):             ~$0.005-0.015
  NSFW (5 frames):             ~$0.005
  MediaPipe (5 frames):        Free
  OCR (1 sample frame):        Free
Audio analysis:
  Whisper:                     ~$0.006
  Haiku toxicity (1 call):     ~$0.001
S3 storage:                    ~$0.001
-----------------------------------------
Total:                         ~$0.008-0.015/min
```

---

## Key Architectural Decisions

### 1. Async Worker Pipeline over Synchronous Processing
**Decision:** Video processing is fully asynchronous via Redis-backed job queue.
**Rationale:** Video analysis takes 10-60 seconds depending on duration. Synchronous API calls would timeout. Async lets us return a job ID immediately, process in background, and notify via webhook.

### 2. Signal Fusion over Single-Model Decisions
**Decision:** Combine multiple ML signals (visual + audio + text) into a unified decision rather than relying on any single model.
**Rationale:** No single model catches everything. YOLO catches visual objects but misses hate speech. Whisper catches audio but misses on-screen text. Fusion reduces false negatives by 40-60% compared to single-signal systems.

### 3. Deterministic Policy Engine over LLM-based Decisions
**Decision:** Moderation decisions use a deterministic policy engine (threshold-based rules) rather than LLM reasoning for standard cases.
**Rationale:** Consistency and auditability. Same content must produce same decision. LLMs are non-deterministic. Reserve GPT-4o for complex edge cases only (post-MVP). Deterministic engine is also 100x cheaper.

### 4. Store Decisions, Not Raw Video
**Decision:** Store moderation decisions, evidence frames, and metadata in Supabase. Raw video stays in S3 (or the platform's own storage). VidSafe references videos by URL/ID.
**Rationale:** Platforms already have video storage. Duplicating multi-TB of video is wasteful. VidSafe stores the intelligence layer (decisions, frames, transcripts).

### 5. Local Models + Cloud APIs Hybrid
**Decision:** Run YOLO, MediaPipe, and PaddleOCR locally (on GPU instances). Use OpenAI Whisper and Haiku via cloud API.
**Rationale:** Visual models run inference on 5-30 frames per video — cloud API latency would be too high for frame-by-frame. Whisper and Haiku are called once per video (audio track, transcript) — cloud API is simpler and auto-scales.

### 6. Redis Job Queue over Kafka (MVP)
**Decision:** Use Redis (via `rq` or `celery`) for job queuing in MVP. Kafka reserved for post-MVP live stream processing.
**Rationale:** Redis is already in the stack for caching. Adding Kafka for MVP is over-engineering. Redis queues handle 1,000+ jobs/hour easily. Migrate to Kafka when live stream processing is needed.

---

## Cross-Cutting Concerns

- **AuthN/AuthZ:** Supabase Auth or JWT; RBAC for moderators, admins, API users; API key auth for external platforms; least privilege.
- **Observability:** Structured logging (request/job IDs), metrics (latency, throughput, model accuracy), dashboards and alerts.
- **Security:** No secrets in code; validate all video URLs; scan uploads for malicious content; audit every moderation decision.
- **Multi-tenancy:** Organization isolation in schema and RLS; tenant-scoped APIs, policies, and caches.

---

## Key Flows (Conceptual)

1. **Video submission:** API call with file/URL -> create video record (status: pending) -> enqueue ingestion job -> return video_id + polling URL.
2. **Ingestion:** Worker pulls video -> FFmpeg extracts audio + frames -> stores frames in S3 -> enqueues visual and audio analysis jobs.
3. **Visual analysis:** Worker pulls frames -> runs YOLO + NSFW + MediaPipe + OCR -> stores per-frame results -> marks visual analysis complete.
4. **Audio analysis:** Worker pulls audio -> Whisper API transcribes -> Haiku classifies toxicity -> stores transcript + scores -> marks audio analysis complete.
5. **Signal fusion + decision:** When both visual and audio complete -> fusion service combines signals -> policy engine applies tenant thresholds -> decision stored -> webhook fired.
6. **Human review:** If confidence is borderline -> video added to review queue -> moderator opens dashboard -> reviews evidence -> makes decision -> logged and webhook fired.

---

## Real-Time and Async

- **REST API:** Synchronous for CRUD (videos, policies, orgs, users, analytics queries).
- **Job Queue (Redis):** Async pipeline for video ingestion, frame extraction, ML inference, signal fusion, webhook delivery.
- **WebSocket:** Optional for real-time dashboard updates (new items in review queue, processing status changes).
- **Kafka (post-MVP):** Real-time video stream processing for live content moderation.

---

## Infrastructure

### Local Development
```
Docker Compose:
  - FastAPI backend (port 8000)
  - Next.js frontend (port 3000)
  - PostgreSQL (port 5432) — or use Supabase cloud
  - Redis (port 6379)
  - Worker containers (1-3 for video processing)
  - MinIO (S3-compatible, port 9000) — local S3 substitute
```

### Production (AWS)
```
  - ECS Fargate: FastAPI (2-4 tasks, auto-scale)
  - ECS Fargate: Worker (2-8 tasks, auto-scale by queue depth)
  - ECS Fargate: Next.js (2 tasks) — or Vercel
  - ElastiCache: Redis (cache + queue)
  - S3: Video and frame storage
  - ALB: Load balancer + TLS termination
  - Supabase: Managed PostgreSQL
  - CloudWatch: Logs, metrics, alarms
  - EC2 GPU (optional): For local YOLO inference at scale
```

---

## References

- **PRD:** docs/PRD.md
- **API:** docs/API_SPEC.md
- **Data model:** docs/DB_SCHEMA.md
- **Deployment:** docs/DEPLOYMENT.md
