# Deployment: VidSafe — AI Video Intelligence & Content Moderation

## Overview

Deployment targets **AWS** for compute, storage, networking, and GPU inference. The application uses **Supabase** (hosted PostgreSQL + Auth) and external AI APIs (OpenAI, Anthropic). This document describes the deployment architecture. VidSafe has unique requirements compared to typical web apps: GPU-capable workers for ML inference, large file handling (videos up to 5GB), and async processing pipelines.

---

## Tech Stack Recap

| Component | Choice |
|-----------|--------|
| **Web app** | Next.js (Node.js); Moderation Dashboard + Admin |
| **Backend** | Python FastAPI; containerized |
| **Workers** | Python; containerized; run ML models (YOLO, MediaPipe, OCR) |
| **Database** | Supabase (PostgreSQL) — external; connection string via env |
| **Cache / Queue** | Redis — ElastiCache or self-managed |
| **AI APIs** | OpenAI Whisper, Claude Haiku, GPT-4o — keys via secrets |
| **ML Models** | YOLO v8, MediaPipe, PaddleOCR — bundled in worker Docker image |
| **Object storage** | AWS S3 (video files, extracted frames, evidence) |
| **Video processing** | FFmpeg — bundled in worker Docker image |
| **Secrets** | AWS Secrets Manager or Parameter Store |
| **Observability** | CloudWatch Logs/Metrics; Sentry for errors |

---

## Docker Setup

### Backend Dockerfile

```dockerfile
# backend/Dockerfile
FROM python:3.11-slim AS base

WORKDIR /app

# System deps
RUN apt-get update && apt-get install -y --no-install-recommends \
    build-essential \
    && rm -rf /var/lib/apt/lists/*

COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY . .

EXPOSE 8000

CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000"]
```

### Worker Dockerfile (ML + FFmpeg)

```dockerfile
# worker/Dockerfile
FROM python:3.11-slim AS base

WORKDIR /app

# System deps: FFmpeg + OpenCV + GPU libs
RUN apt-get update && apt-get install -y --no-install-recommends \
    ffmpeg \
    libgl1-mesa-glx \
    libglib2.0-0 \
    libsm6 \
    libxext6 \
    libxrender-dev \
    && rm -rf /var/lib/apt/lists/*

COPY requirements-worker.txt .
RUN pip install --no-cache-dir -r requirements-worker.txt

# Download YOLO model weights at build time
RUN python -c "from ultralytics import YOLO; YOLO('yolov8n.pt')"

COPY . .

CMD ["python", "-m", "app.workers.main"]
```

### Frontend Dockerfile

```dockerfile
# frontend/Dockerfile
FROM node:20-alpine AS builder

WORKDIR /app
COPY package*.json ./
RUN npm ci
COPY . .
RUN npm run build

FROM node:20-alpine AS runner
WORKDIR /app
COPY --from=builder /app/.next ./.next
COPY --from=builder /app/public ./public
COPY --from=builder /app/node_modules ./node_modules
COPY --from=builder /app/package.json ./

EXPOSE 3000
CMD ["npm", "start"]
```

### Docker Compose (Local Development)

```yaml
# docker-compose.yml
version: "3.9"

services:
  backend:
    build: ./backend
    ports:
      - "8000:8000"
    env_file: .env
    depends_on:
      - redis
      - minio
    volumes:
      - ./backend:/app

  worker:
    build:
      context: ./backend
      dockerfile: Dockerfile.worker
    env_file: .env
    depends_on:
      - redis
      - minio
    deploy:
      replicas: 2

  frontend:
    build: ./frontend
    ports:
      - "3000:3000"
    env_file: .env.frontend
    depends_on:
      - backend

  redis:
    image: redis:7-alpine
    ports:
      - "6379:6379"
    volumes:
      - redis_data:/data

  minio:
    image: minio/minio
    ports:
      - "9000:9000"
      - "9001:9001"
    environment:
      MINIO_ROOT_USER: minioadmin
      MINIO_ROOT_PASSWORD: minioadmin
    command: server /data --console-address ":9001"
    volumes:
      - minio_data:/data

volumes:
  redis_data:
  minio_data:
```

---

## AWS Architecture (Production)

### Compute

- **Backend (FastAPI):** ECS Fargate; 2-4 tasks; CPU-optimized (1 vCPU, 2GB RAM); auto-scale on CPU/request count.
- **Workers (ML Pipeline):** Two options:
  - **Option A (CPU inference):** ECS Fargate; 2-8 tasks; 2 vCPU, 4GB RAM; auto-scale by Redis queue depth. YOLO v8 nano runs on CPU at ~100ms/frame.
  - **Option B (GPU inference):** EC2 g4dn.xlarge (T4 GPU); 1-4 instances; auto-scale by queue depth. YOLO v8 runs at ~20ms/frame. Use for >10K videos/day.
- **Frontend (Next.js):** ECS Fargate (1-2 tasks) or Vercel (simpler, free tier).
- **Scaling triggers:**
  - Backend: CPU > 70% or request count > 500/min
  - Workers: Redis queue depth > 50 jobs

### Networking

- **VPC:** Private subnets for backend, workers, Redis. Public subnets for ALB.
- **ALB:** TLS termination; route `/api` -> FastAPI, `/` -> Next.js (or split by subdomain).
- **Security Groups:**
  - ALB: 443 inbound from internet
  - Backend: 8000 from ALB only
  - Workers: no inbound (outbound only to S3, Redis, APIs)
  - Redis: 6379 from backend + workers only

### Data and Caching

- **Supabase:** Hosted PostgreSQL; connection string in Secrets Manager; use connection pooler for ECS tasks.
- **Redis (ElastiCache):** Single node (cache.t3.medium for MVP); used for job queue, result cache, rate limiting.
- **S3 Buckets:**
  - `vidsafe-videos-{env}` — uploaded/referenced videos
  - `vidsafe-frames-{env}` — extracted evidence frames
  - Lifecycle: auto-delete frames after 90 days; video references kept indefinitely
  - IAM: Backend + workers have PutObject/GetObject; presigned URLs for dashboard downloads

---

## Environment Variables

### Backend + Workers

```env
# Database
SUPABASE_URL=https://xxx.supabase.co
SUPABASE_ANON_KEY=eyJ...
SUPABASE_SERVICE_ROLE_KEY=eyJ...
DATABASE_URL=postgresql://postgres:xxx@db.xxx.supabase.co:5432/postgres

# Redis
REDIS_URL=redis://elasticache-endpoint:6379

# AI APIs
OPENAI_API_KEY=sk-...
ANTHROPIC_API_KEY=sk-ant-...

# AWS S3
AWS_S3_BUCKET_VIDEOS=vidsafe-videos-prod
AWS_S3_BUCKET_FRAMES=vidsafe-frames-prod
AWS_ACCESS_KEY_ID=AKIA...
AWS_SECRET_ACCESS_KEY=...
AWS_REGION=ap-south-1

# App
APP_ENV=production
API_BASE_URL=https://api.vidsafe.aiwithdhruv.com
FRONTEND_URL=https://vidsafe.aiwithdhruv.com
JWT_SECRET=...

# Notifications
SLACK_WEBHOOK_URL=https://hooks.slack.com/services/...

# Worker Config
WORKER_CONCURRENCY=4
FRAME_EXTRACTION_FPS=5
YOLO_MODEL=yolov8n.pt
AUTO_MODERATE_THRESHOLD=0.95

# Observability
SENTRY_DSN=https://...@sentry.io/...
LOG_LEVEL=INFO
```

### Frontend

```env
NEXT_PUBLIC_API_URL=https://api.vidsafe.aiwithdhruv.com/api/v1
NEXT_PUBLIC_SUPABASE_URL=https://xxx.supabase.co
NEXT_PUBLIC_SUPABASE_ANON_KEY=eyJ...
NEXT_PUBLIC_APP_ENV=production
```

---

## CI/CD Pipeline (GitHub Actions)

```yaml
# .github/workflows/deploy.yml
name: Deploy VidSafe

on:
  push:
    branches: [main]
  pull_request:
    branches: [main]

jobs:
  test:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v4
      - uses: actions/setup-python@v5
        with:
          python-version: "3.11"
      - run: pip install -r backend/requirements.txt -r backend/requirements-dev.txt
      - run: cd backend && pytest --cov
      - uses: actions/setup-node@v4
        with:
          node-version: "20"
      - run: cd frontend && npm ci && npm run lint && npm run build

  build-and-push:
    needs: test
    if: github.ref == 'refs/heads/main'
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v4
      - uses: aws-actions/configure-aws-credentials@v4
        with:
          aws-access-key-id: ${{ secrets.AWS_ACCESS_KEY_ID }}
          aws-secret-access-key: ${{ secrets.AWS_SECRET_ACCESS_KEY }}
          aws-region: ap-south-1
      - uses: aws-actions/amazon-ecr-login@v2
      - run: |
          docker build -t $ECR_REGISTRY/vidsafe-backend:$GITHUB_SHA backend/
          docker build -t $ECR_REGISTRY/vidsafe-worker:$GITHUB_SHA -f backend/Dockerfile.worker backend/
          docker build -t $ECR_REGISTRY/vidsafe-frontend:$GITHUB_SHA frontend/
          docker push $ECR_REGISTRY/vidsafe-backend:$GITHUB_SHA
          docker push $ECR_REGISTRY/vidsafe-worker:$GITHUB_SHA
          docker push $ECR_REGISTRY/vidsafe-frontend:$GITHUB_SHA

  deploy:
    needs: build-and-push
    runs-on: ubuntu-latest
    steps:
      - run: |
          aws ecs update-service --cluster vidsafe --service vidsafe-backend --force-new-deployment
          aws ecs update-service --cluster vidsafe --service vidsafe-worker --force-new-deployment
          aws ecs update-service --cluster vidsafe --service vidsafe-frontend --force-new-deployment
```

---

## Monitoring and Health Checks

### Health Endpoints

- `GET /health` — Basic: DB, Redis, S3 connectivity. Used by ALB target group health check.
- `GET /health/detailed` — Component-level: models loaded, queue depth, worker count, S3 access. Admin-only.

### CloudWatch Alarms

| Alarm | Threshold | Action |
|-------|-----------|--------|
| API error rate | > 5% for 5 min | SNS -> Slack |
| API latency p95 | > 2s for 5 min | SNS -> Slack |
| Queue depth | > 100 for 10 min | Auto-scale workers |
| Worker failures | > 10 in 15 min | SNS -> Slack |
| S3 put failures | > 5 in 5 min | SNS -> Slack |
| Redis memory | > 80% | SNS -> email |

### Custom Metrics (CloudWatch)

- `vidsafe.videos.processed` — Count per minute
- `vidsafe.videos.processing_time` — Seconds (p50, p95, p99)
- `vidsafe.ai.cost_usd` — AI inference cost per video
- `vidsafe.queue.depth` — Redis job queue size
- `vidsafe.moderation.auto_rate` — % auto-moderated
- `vidsafe.moderation.false_positive_rate` — Tracked weekly

### Sentry Integration

- Backend: `sentry-sdk[fastapi]` with `traces_sample_rate=0.1`
- Workers: `sentry-sdk` with full error capture on processing failures
- Frontend: `@sentry/nextjs` for client-side errors

---

## Environments

| Environment | Backend | Workers | Redis | S3 | Database |
|-------------|---------|---------|-------|-----|----------|
| **Local** | Docker (port 8000) | Docker (2 replicas) | Docker (port 6379) | MinIO (port 9000) | Supabase cloud (dev project) |
| **Staging** | ECS Fargate (1 task) | ECS Fargate (1 task) | ElastiCache (t3.micro) | S3 (staging bucket) | Supabase (staging project) |
| **Production** | ECS Fargate (2-4 tasks) | ECS Fargate (2-8 tasks) | ElastiCache (t3.medium) | S3 (prod bucket) | Supabase (prod project) |

---

## Security

- **IAM:** Least-privilege roles for ECS tasks (S3, ECR, CloudWatch, Secrets Manager only).
- **Secrets:** All API keys and credentials in AWS Secrets Manager. Rotated quarterly.
- **Network:** No public access to Redis, workers, or database. All traffic via ALB (TLS only).
- **Video scanning:** Uploaded videos scanned for malicious payloads before processing.
- **PII:** Video content is not logged. Only metadata, decisions, and evidence frames are stored.

---

## DNS and TLS

- **Route 53:** `vidsafe.aiwithdhruv.com` -> ALB (frontend), `api.vidsafe.aiwithdhruv.com` -> ALB (backend)
- **ACM:** TLS certificates for both domains. Auto-renewal.
- **HTTPS only** in production. HTTP redirected to HTTPS.

---

## References

- **PRD:** docs/PRD.md
- **Architecture:** docs/ARCHITECTURE.md
- **API:** docs/API_SPEC.md
- **DB schema:** docs/DB_SCHEMA.md
