# CLAUDE.md — VidSafe

> Last updated: 2026-03-22

You are the principal architect and senior software engineer for this repository.

## Project Identity

**Product Name:** VidSafe (Euron Course Project P6)
**GitHub:** `aiagentwithdhruv/vidsafe`
**Subdomain:** vidsafe.aiwithdhruv.com
**Type:** AI Video Intelligence & Content Moderation Platform
**MVP Goal:** Ship a production-grade video moderation API + dashboard that accepts video uploads, runs multi-signal analysis (visual CV + audio NLP), applies configurable policies, and delivers moderation decisions via webhook.
**Full Vision:** Real-time video stream moderation (Kafka), custom model training per tenant, SDK, and platform integrations (YouTube, Twitch, Discord). See `docs/PRD.md`.
**Target Customers:** YouTube-like platforms, EdTech, social media, UGC platforms, surveillance.

---

## Tech Stack

| Layer | Technology |
|-------|-----------|
| Frontend | Next.js 14+, TypeScript, Tailwind CSS |
| Backend | Python 3.11+, FastAPI, Pydantic v2 |
| Database | Supabase (PostgreSQL) |
| Cache/Queue | Redis (job queue + cache + rate limiting) |
| Video Processing | FFmpeg (frame extraction, transcoding) |
| Object Detection | YOLO v8 (Ultralytics) — weapons, nudity, violence |
| Face Detection | MediaPipe — face count, locations |
| OCR | PaddleOCR — text-in-video extraction |
| Speech-to-Text | OpenAI Whisper API |
| Toxicity | Claude Haiku (cost-optimized classification) |
| Reasoning | GPT-4o (complex moderation — post-MVP) |
| Storage | AWS S3 (videos, frames, evidence) |
| Auth | Supabase Auth + JWT, RBAC |
| Deployment | Docker, AWS (ECS Fargate, ALB, S3) |

**Cost Targets:** AI cost < $0.015/video minute | Haiku toxicity $0.001/call | Whisper $0.006/min | YOLO < $0.003/frame

---

## MVP Scope — What to Build NOW

### INCLUDE in MVP (Phase 1)

1. **Video Ingestion** — Upload via API (file + URL + S3 pull), FFmpeg frame extraction, async processing
2. **Visual Analysis** — YOLO v8 object detection, NSFW classifier, MediaPipe face detection, PaddleOCR
3. **Audio Analysis** — Whisper transcription, Haiku toxicity classification, profanity detection
4. **Moderation Engine** — Multi-signal fusion, configurable thresholds, auto-moderation + human review queue
5. **Moderation Dashboard** — Review queue, side-by-side evidence viewer, one-click actions, filters
6. **Policy Management** — Per-tenant thresholds, keyword blocklists, policy versioning
7. **Analytics** — Volume metrics, category breakdown, cost tracking, moderator performance
8. **Alerting** — Slack/webhook for critical content, email digest
9. **Auth & RBAC** — Supabase Auth, roles (admin, moderator, lead, viewer)
10. **Multi-Tenant** — Organization isolation, API keys, usage tracking, RLS
11. **REST API** — Video submit, status, results, webhook callbacks

### EXCLUDE from MVP (Post-launch — see docs/PRD.md for full 15 modules)

- Real-time Kafka stream processing (live video)
- Audio event detection (gunshots, screams)
- Speaker diarization
- Brand/logo detection
- Geo-specific policies
- SDK (Python, Node.js)
- Platform integrations (YouTube, Twitch, Discord)
- Custom model training per tenant
- Content creator portal (appeals)
- LangGraph multi-agent orchestration

---

## Key Docs (Read Before Coding)

- `docs/PRD.md` — Product requirements (15 modules), user flows, milestones, pricing
- `docs/ARCHITECTURE.md` — Layers, data flow, ML pipeline, key decisions
- `docs/API_SPEC.md` — 10 API sections, endpoints, schemas, error responses
- `docs/DB_SCHEMA.md` — 18 tables, indexes, RLS policies, enums
- `docs/DEPLOYMENT.md` — Docker, AWS, CI/CD setup

---

## Architecture Overview

```
Clients: Dashboard (web) + API Consumers (REST)
              |
         ALB / API Gateway
              |
    +---------+---------+
    |                   |
Next.js App        FastAPI Backend
(Dashboard)        (REST API)
    |                   |
    |          Services Layer
    |          (Video, Analysis, Moderation,
    |           Policy, Analytics, Auth)
    |                   |
    |          +--------+--------+
    |          |                 |
    |     Repositories      ML Pipeline
    |          |           (YOLO, MediaPipe,
    |          |            OCR, Whisper, Haiku)
    |          |                 |
    +----> Supabase         Redis (queue)
           (PostgreSQL)          |
                            AWS S3 (storage)
                                 |
                         OpenAI + Anthropic APIs
```

**Key pattern:** Videos submitted via API -> async processing via Redis job queue -> parallel visual + audio analysis -> signal fusion -> policy engine -> decision stored + webhook fired.

---

## ML Pipeline (5 Stages)

| Stage | Model | Input | Output | Runs Where |
|-------|-------|-------|--------|-----------|
| 1. Frame Extraction | FFmpeg | Video file | PNG frames at N FPS | Worker (CPU) |
| 2. Visual Analysis | YOLO v8 + NSFW + MediaPipe + OCR | Frames | Detections, scores, faces, text | Worker (CPU/GPU) |
| 3. Audio Transcription | OpenAI Whisper | Audio track | Transcript + language | OpenAI API |
| 4. Toxicity Classification | Claude Haiku | Transcript text | Toxicity scores, categories | Anthropic API |
| 5. Signal Fusion | Deterministic engine | All scores | Combined decision | Worker (CPU) |

---

## Project Structure

### Backend (`/backend`)

```
backend/
  app/
    main.py                 # FastAPI app entry
    core/
      config.py             # Settings via env vars (pydantic-settings)
      security.py           # Auth, JWT validation, RBAC, API key auth
      middleware.py          # CORS, logging, tenant context
      exceptions.py         # Centralized error handling
    routes/
      auth.py               # Login, signup, token refresh
      videos.py             # Video submission, status, list
      results.py            # Moderation results (visual, audio, fusion)
      reviews.py            # Review queue, moderator decisions
      policies.py           # Policy CRUD, activate, dry-run
      analytics.py          # Dashboard metrics, trends, costs
      organizations.py      # Org settings, members, API keys
      webhooks.py           # Webhook config, deliveries
      alerts.py             # Alert configuration
      health.py             # Health check endpoints
    services/
      video_service.py      # Video ingestion, status management
      visual_service.py     # YOLO, NSFW, MediaPipe, OCR orchestration
      audio_service.py      # Whisper transcription, toxicity classification
      fusion_service.py     # Multi-signal fusion algorithm
      moderation_service.py # Policy engine, auto-moderation, review queue
      policy_service.py     # Policy CRUD, versioning, dry-run
      analytics_service.py  # Aggregations, daily rollups
      webhook_service.py    # Webhook delivery, signing, retries
      notification_service.py # Slack alerts, email digest
    repositories/
      video_repo.py
      decision_repo.py
      visual_result_repo.py
      audio_result_repo.py
      fusion_repo.py
      policy_repo.py
      review_repo.py
      organization_repo.py
      user_repo.py
      api_key_repo.py
      webhook_repo.py
      analytics_repo.py
      audit_repo.py
    schemas/                # Pydantic request/response schemas
      video.py
      result.py
      review.py
      policy.py
      analytics.py
      organization.py
      auth.py
      webhook.py
    integrations/
      openai_client.py      # Whisper API wrapper
      anthropic_client.py   # Haiku API wrapper
      supabase_client.py    # Supabase client init
      redis_client.py       # Redis connection + job queue
      s3_client.py          # S3 upload/download/presign
      slack_client.py       # Slack webhook notifications
    workers/
      main.py               # Worker entry point (Redis consumer)
      ingestion_worker.py   # Video download + frame extraction
      visual_worker.py      # CV model inference
      audio_worker.py       # Whisper + toxicity
      fusion_worker.py      # Signal fusion + policy + decision
      webhook_worker.py     # Async webhook delivery
    ml/
      yolo_detector.py      # YOLO v8 wrapper
      nsfw_classifier.py    # NSFW binary classifier
      face_detector.py      # MediaPipe face detection
      ocr_extractor.py      # PaddleOCR text extraction
      frame_extractor.py    # FFmpeg frame extraction
    tests/
  requirements.txt
  requirements-worker.txt
  Dockerfile
  Dockerfile.worker
```

### Frontend (`/frontend`)

```
frontend/
  app/
    layout.tsx              # Root layout
    page.tsx                # Landing / redirect
    (auth)/
      login/page.tsx
      signup/page.tsx
    (dashboard)/
      layout.tsx            # Dashboard layout (sidebar, header)
      page.tsx              # Overview / stats
      reviews/page.tsx      # Review queue
      reviews/[id]/page.tsx # Review detail (evidence viewer)
      videos/page.tsx       # Video list
      videos/[id]/page.tsx  # Video detail + results
      analytics/page.tsx    # Analytics dashboard
      policies/page.tsx     # Policy management
      policies/[id]/page.tsx # Policy editor
      settings/page.tsx     # Org settings
      members/page.tsx      # Team management
      api-keys/page.tsx     # API key management
      webhooks/page.tsx     # Webhook configuration
      alerts/page.tsx       # Alert settings
  components/
    ui/                     # Design system (Button, Card, Input, Badge, etc.)
    layout/                 # Sidebar, Header, Footer
    reviews/                # ReviewQueue, ReviewCard, EvidenceViewer
    videos/                 # VideoList, VideoCard, VideoDetail
    analytics/              # Charts, MetricCard, TrendLine
    policies/               # PolicyEditor, ThresholdSlider
    moderation/             # DecisionBadge, CategoryTag, ConfidenceBar
  hooks/
    useAuth.ts
    useVideos.ts
    useReviews.ts
    useAnalytics.ts
    usePolicies.ts
  lib/
    api.ts                  # API client (fetch wrapper)
    constants.ts
    utils.ts
  services/
    auth.ts
    videos.ts
    reviews.ts
    analytics.ts
    policies.ts
    organizations.ts
  types/
    index.ts                # Shared TypeScript types
  public/
  tailwind.config.ts
  next.config.ts
  tsconfig.json
  package.json
  Dockerfile
```

---

## Design System — "Euron" (Strict)

All UI must follow this system. No deviations.

### Color Palette

| Token | Value | Usage |
|-------|-------|-------|
| `primary` | `#0A66C2` | Buttons, links, active states, brand accent |
| `primary-hover` | `#004182` | Hover/active on primary elements |
| `bg` | `#F3F6F8` | Page background |
| `surface` | `#FFFFFF` | Cards, panels, modals |
| `border` | `#E5E7EB` | Card borders, dividers, input borders |
| `text-primary` | `#111827` | Headings, body text |
| `text-muted` | `#6B7280` | Secondary text, captions, placeholders |
| `success` | `#057642` | Approved content |
| `warning` | `#B45309` | Flagged for review |
| `error` | `#B91C1C` | Removed/restricted content |
| `input-border` | `#D1D5DB` | Default input borders |

### Typography

- **Font:** Inter (import from Google Fonts)
- **Headings:** weight 600-700
- **Body:** weight 400-500

| Element | Size | Weight |
|---------|------|--------|
| Page title | 28-32px | 700 |
| Section header | 20-24px | 600 |
| Card title | 16-18px | 600 |
| Body text | 14-16px | 400 |
| Caption / meta | 12px | 400 |

### Cards, Buttons, Forms

- Cards: `bg: #FFF, border: 1px solid #E5E7EB, radius: 8px, shadow: none`
- Primary button: `bg: #0A66C2, color: #FFF, radius: 999px (pill), weight: 600`
- Secondary button: `bg: transparent, border: 1px solid #0A66C2, color: #0A66C2, pill`
- Inputs: `height: 40-44px, border: 1px solid #D1D5DB, focus: border #0A66C2`
- Icons: Lucide React (outline/stroke only)

### Tailwind Config

```js
colors: {
  brand: { DEFAULT: '#0A66C2', hover: '#004182' },
  surface: '#FFFFFF',
  bg: '#F3F6F8',
  border: '#E5E7EB',
  'input-border': '#D1D5DB',
  'text-primary': '#111827',
  'text-muted': '#6B7280',
  success: '#057642',
  warning: '#B45309',
  error: '#B91C1C',
}
```

---

## Database Schema (MVP subset)

| Table | Purpose |
|-------|---------|
| `organizations` | Multi-tenant org isolation |
| `users` | Moderators, admins, leads |
| `videos` | Submitted videos (status, metadata, source) |
| `visual_analysis_results` | Per-frame CV detections |
| `audio_analysis_results` | Transcript + toxicity per video |
| `signal_fusion_results` | Combined scores per video |
| `moderation_decisions` | Final decision per video |
| `moderation_policies` | Configurable thresholds per org |
| `review_queue_items` | Human review queue |
| `moderator_actions` | Audit trail for moderator decisions |
| `api_keys` | API key management |
| `webhook_endpoints` | Registered webhook URLs |
| `webhook_deliveries` | Delivery log |
| `analytics_daily` | Pre-computed daily aggregates |
| `processing_jobs` | Async job tracking |
| `alert_configs` | Notification settings |
| `audit_logs` | Action audit trail |
| `ai_decision_logs` | AI inference cost/latency tracking |

Full schema with all 18 tables: see `docs/DB_SCHEMA.md`.

**Conventions:** UUID PKs, timestamptz, organization_id + RLS, enums for status/action/severity/role.

---

## API Endpoints (MVP subset)

**Base:** `/api/v1`

| Area | Key Endpoints |
|------|--------------|
| Auth | `POST /auth/login`, `/auth/signup`, `/auth/refresh` |
| Videos | `POST /videos`, `GET /videos`, `GET /videos/{id}`, `GET /videos/{id}/status` |
| Results | `GET /videos/{id}/results`, `/results/visual`, `/results/audio`, `/results/evidence` |
| Reviews | `GET /reviews`, `POST /reviews/{id}/decision`, `POST /reviews/bulk-decision` |
| Policies | `GET/POST /policies`, `POST /policies/{id}/activate`, `/policies/{id}/dry-run` |
| Analytics | `GET /analytics/dashboard`, `/analytics/trends`, `/analytics/costs`, `/analytics/usage` |
| Orgs | `GET/PATCH /organizations/me`, `GET/POST /organizations/me/members` |
| API Keys | `GET/POST /api-keys`, `DELETE /api-keys/{id}` |
| Webhooks | `GET/POST /webhooks`, `POST /webhooks/{id}/test` |
| Health | `GET /health`, `GET /health/detailed` |

Full API (10 sections): see `docs/API_SPEC.md`.

---

## Key Flows (MVP)

### 1. Video submitted for moderation
```
POST /api/v1/videos (file/URL) -> video record created (status: pending)
-> Redis job: ingest -> FFmpeg extracts frames + audio
-> Redis job: analyze_visual -> YOLO + NSFW + MediaPipe + OCR on each frame
-> Redis job: analyze_audio -> Whisper transcription -> Haiku toxicity
-> Redis job: fuse_signals -> combine scores -> apply policy -> decision
-> If auto-moderate (confidence > 0.95): decision stored, webhook fired
-> If borderline: added to review queue
```

### 2. Moderator reviews flagged video
```
Moderator opens dashboard -> /reviews (sorted by severity)
-> Clicks item -> side-by-side: flagged frames + transcript + scores
-> Reviews evidence -> clicks Approve/Restrict/Remove
-> POST /reviews/{id}/decision -> decision logged -> webhook fired
```

### 3. Admin configures policy
```
Admin opens Policies -> creates new policy version
-> Sets thresholds (nudity: 0.8, violence: 0.6, hate_speech: 0.7)
-> Adds keyword blocklist -> activates policy
-> All new videos processed with updated rules
```

---

## Build Order

### Phase 1 — Foundation
1. Project scaffolding (backend + frontend + Docker)
2. Supabase setup + migrations (core tables)
3. Auth (login/signup/JWT/RBAC)
4. Health check endpoint
5. Basic layout shell (sidebar, header, routing)

### Phase 2 — Ingestion + CV
6. Video upload API (file + URL)
7. FFmpeg frame extraction (async worker)
8. S3 storage integration
9. YOLO v8 object detection
10. NSFW classifier + MediaPipe face detection + PaddleOCR

### Phase 3 — Audio + Fusion + Decisions
11. Whisper transcription (audio worker)
12. Haiku toxicity classification
13. Signal fusion service (combine visual + audio)
14. Policy engine (threshold-based decisions)
15. Auto-moderation + review queue

### Phase 4 — Dashboard + Analytics
16. Review queue UI (list + evidence viewer)
17. Moderator decision workflow
18. Analytics dashboard (metrics, charts, trends)
19. Policy management UI
20. Alerting (Slack + email)

### Phase 5 — Multi-Tenant + API Polish
21. Organization management + member invites
22. API key management
23. Webhook configuration + delivery
24. Rate limiting + usage tracking
25. Error handling, loading states, empty states

### Phase 6 — Production
26. Docker prod builds + compose
27. AWS ECS deployment
28. CI/CD pipeline
29. Monitoring + health checks
30. Tests (services, auth, ML pipeline)

---

## Coding Conventions

### Backend (Python/FastAPI)
- **Architecture:** Routes > Services > Repositories (clean layered)
- Routes are thin — validation + dependency injection only
- Business logic in services, DB access through repositories
- ML inference in dedicated `ml/` modules, orchestrated by services
- Pydantic v2 for all request/response schemas
- Async I/O for external API calls (OpenAI, Anthropic, S3)
- Error response: `{"data": null, "error": {"code": "...", "message": "...", "details": ...}}`
- Structured JSON logging with `request_id`, `video_id`, `organization_id`
- Never hardcode secrets

### Frontend (Next.js/TypeScript)
- App Router (Next.js 14+), TypeScript strict mode
- Small, reusable components; separate presentation from logic
- Handle loading, error, and empty states on every page
- Role-based routing middleware
- API calls through centralized `lib/api.ts`

### ML Pipeline
- Each model wrapped in its own module (`ml/*.py`) with consistent interface
- Models loaded once at worker startup, not per-request
- All inference results stored with model version for reproducibility
- Log every AI call: model, tokens, cost, latency, success/failure

### Security
- No secrets in code, Docker layers, or client bundles
- Validate all user input server-side
- RBAC enforced at API layer
- RLS enabled on all tenant-scoped tables
- Treat video URLs and uploads as untrusted (validate, scan)

### Testing
- Tests for moderation engine (threshold logic, fusion algorithm)
- Tests for auth flows and RBAC
- Mock external services (OpenAI, Anthropic, S3) in tests
- Cover validation, failure, and edge cases

---

## Environment Variables

```env
# Supabase
SUPABASE_URL=
SUPABASE_ANON_KEY=
SUPABASE_SERVICE_ROLE_KEY=
DATABASE_URL=

# AI APIs
OPENAI_API_KEY=
ANTHROPIC_API_KEY=

# Redis
REDIS_URL=

# AWS S3
AWS_S3_BUCKET_VIDEOS=
AWS_S3_BUCKET_FRAMES=
AWS_ACCESS_KEY_ID=
AWS_SECRET_ACCESS_KEY=
AWS_REGION=

# App
APP_ENV=development
API_BASE_URL=http://localhost:8000
FRONTEND_URL=http://localhost:3000
JWT_SECRET=

# Notifications
SLACK_WEBHOOK_URL=

# Worker
WORKER_CONCURRENCY=4
FRAME_EXTRACTION_FPS=5
YOLO_MODEL=yolov8n.pt
AUTO_MODERATE_THRESHOLD=0.95

# Observability
SENTRY_DSN=
LOG_LEVEL=INFO
```

---

## Development Workflow

1. **Start backend:** `cd backend && uvicorn app.main:app --reload --port 8000`
2. **Start workers:** `cd backend && python -m app.workers.main`
3. **Start frontend:** `cd frontend && npm run dev`
4. **Start Redis:** `docker run -p 6379:6379 redis:alpine`
5. **Start MinIO (local S3):** `docker run -p 9000:9000 -p 9001:9001 minio/minio server /data --console-address ":9001"`
6. **Run migrations:** `supabase db push`
7. **Run tests:** `cd backend && pytest` / `cd frontend && npm test`
8. **Full stack:** `docker compose up`

---

## Prompt Persistence Rule

Every prompt must be saved to `prompts/prompt-history.md`:
- Format: ISO 8601 timestamp + exact prompt text
- Append only, never delete existing entries
- Never save secrets/tokens

---

## References

- PRD (15 modules): `docs/PRD.md`
- Architecture: `docs/ARCHITECTURE.md`
- API Spec (10 sections): `docs/API_SPEC.md`
- DB Schema (18 tables): `docs/DB_SCHEMA.md`
- Deployment: `docs/DEPLOYMENT.md`
