# VidSafe — P6 Build Prompt

> Copy this prompt into a new Claude Code chat to build VidSafe from the Phase 1 docs.

---

## THE PROMPT (copy below this line)

```
## PROJECT TAG: P6
```

You are the principal architect for **VidSafe** — an AI Video Intelligence & Content Moderation Platform.

### Context

All Phase 1 documentation has been generated and confirmed. You must now build the project following these specs exactly:

- `CLAUDE.md` — Project identity, tech stack, structure, conventions
- `docs/PRD.md` — Product requirements (15 modules), user flows, milestones, pricing
- `docs/ARCHITECTURE.md` — System architecture, ML pipeline, key decisions
- `docs/API_SPEC.md` — 10 API sections, endpoints, schemas, errors
- `docs/DB_SCHEMA.md` — 18 tables, indexes, RLS, enums
- `docs/DEPLOYMENT.md` — Docker, AWS ECS, CI/CD, monitoring

**Local Path:** `Euron/Zero-to-Production-AI-Product-Engineering/video-intelligence/`
**GitHub:** `aiagentwithdhruv/vidsafe`
**Subdomain:** vidsafe.aiwithdhruv.com

### Your Task — Phase 2: Build the Project

Read ALL docs in the `docs/` folder and `CLAUDE.md` first. Then execute this build order:

#### Step 1: Project Scaffolding
1. Create `backend/` folder structure matching CLAUDE.md (routes, services, repositories, schemas, integrations, workers, ml, core, tests)
2. Create `frontend/` folder structure matching CLAUDE.md (app router pages, components, hooks, lib, services, types)
3. Create `backend/requirements.txt` and `backend/requirements-worker.txt`
4. Create `frontend/package.json` with all dependencies
5. Create `.env.example` with all environment variables from CLAUDE.md

#### Step 2: Docker Setup
1. `backend/Dockerfile` — FastAPI production container
2. `backend/Dockerfile.worker` — ML worker with FFmpeg + YOLO + MediaPipe + PaddleOCR
3. `frontend/Dockerfile` — Next.js production container
4. `docker-compose.yml` — Full local dev stack (backend, worker x2, frontend, Redis, MinIO)

#### Step 3: Backend — Core
1. `app/main.py` — FastAPI app with CORS, middleware, router mounting
2. `app/core/config.py` — Pydantic Settings from env vars
3. `app/core/security.py` — JWT validation, API key auth, RBAC decorator
4. `app/core/middleware.py` — Request logging, tenant context extraction
5. `app/core/exceptions.py` — Centralized error handling, consistent error response format
6. `app/routes/health.py` — Health check (DB, Redis, S3)
7. `app/routes/auth.py` — Login, signup, token refresh
8. All Pydantic schemas in `app/schemas/`

#### Step 4: Backend — Integrations
1. `app/integrations/supabase_client.py`
2. `app/integrations/redis_client.py` — Connection + job queue helpers
3. `app/integrations/s3_client.py` — Upload, download, presigned URL
4. `app/integrations/openai_client.py` — Whisper wrapper
5. `app/integrations/anthropic_client.py` — Haiku wrapper
6. `app/integrations/slack_client.py` — Webhook notification

#### Step 5: Backend — ML Pipeline
1. `app/ml/frame_extractor.py` — FFmpeg frame extraction
2. `app/ml/yolo_detector.py` — YOLO v8 wrapper (load model, detect objects)
3. `app/ml/nsfw_classifier.py` — NSFW binary classification
4. `app/ml/face_detector.py` — MediaPipe face detection
5. `app/ml/ocr_extractor.py` — PaddleOCR text extraction

#### Step 6: Backend — Services + Repositories
1. All repositories in `app/repositories/` (one per table/entity)
2. `app/services/video_service.py` — Ingestion, status management
3. `app/services/visual_service.py` — Orchestrate CV models
4. `app/services/audio_service.py` — Whisper + toxicity
5. `app/services/fusion_service.py` — Multi-signal combination
6. `app/services/moderation_service.py` — Policy engine, auto-mod, review queue
7. `app/services/policy_service.py` — Policy CRUD, versioning
8. `app/services/analytics_service.py` — Aggregations, daily rollups
9. `app/services/webhook_service.py` — Delivery, signing, retries
10. `app/services/notification_service.py` — Slack/email alerts

#### Step 7: Backend — Routes (REST API)
1. All routes in `app/routes/` matching API_SPEC.md
2. Videos, results, reviews, policies, analytics, organizations, api-keys, webhooks, alerts

#### Step 8: Backend — Workers
1. `app/workers/main.py` — Redis consumer entry point
2. `app/workers/ingestion_worker.py` — Download video + extract frames
3. `app/workers/visual_worker.py` — Run CV models on frames
4. `app/workers/audio_worker.py` — Whisper + toxicity
5. `app/workers/fusion_worker.py` — Signal fusion + policy + decision
6. `app/workers/webhook_worker.py` — Async webhook delivery

#### Step 9: Frontend
1. Root layout with Inter font, Tailwind config matching Euron design system
2. Auth pages (login, signup)
3. Dashboard layout (sidebar, header)
4. Review queue page + evidence viewer
5. Video list + detail pages
6. Analytics dashboard with charts
7. Policy management page
8. Settings (org, members, API keys, webhooks, alerts)
9. All components in `components/` (ui primitives, domain-specific)
10. API client in `lib/api.ts`
11. TypeScript types in `types/index.ts`

#### Step 10: Database
1. Supabase migrations for all 18 tables from DB_SCHEMA.md
2. Enum creation
3. RLS policies
4. Indexes
5. Seed data (test organization, admin user, sample policy)

#### Step 11: Finalize
1. `README.md` matching the README-TEMPLATE.md in the course folder
2. `.gitignore` (Python, Node, env files, model weights)
3. Basic tests for moderation engine, auth, and API endpoints
4. GitHub repo creation and push

### Rules

- Follow the architecture and specs from Phase 1 docs EXACTLY. Do not deviate.
- Use the engineering rules in CLAUDE.md (ai-coding-rules).
- All database tables must be multi-tenant (organization_id scoping + RLS).
- All APIs versioned at /api/v1/.
- Separate probabilistic AI (LLM decisions) from deterministic code (execution).
- Cost-optimize AI: Haiku for classification, GPT-4o only for reasoning.
- Production-ready code only. No toy implementations.
- Euron design system for all UI. No deviations.

### Tech Stack

| Layer | Technology |
|-------|-----------|
| Frontend | Next.js 14+, TypeScript, Tailwind CSS |
| Backend | Python 3.11+, FastAPI, Pydantic v2 |
| Database | Supabase (PostgreSQL) |
| Cache/Queue | Redis |
| Video | FFmpeg |
| CV Models | YOLO v8, MediaPipe, PaddleOCR |
| AI APIs | OpenAI Whisper, Claude Haiku, GPT-4o |
| Storage | AWS S3 |
| Auth | Supabase Auth + JWT, RBAC |
| Deployment | Docker, AWS (ECS Fargate, ALB) |

**START NOW: Read all docs, then begin Step 1.**
