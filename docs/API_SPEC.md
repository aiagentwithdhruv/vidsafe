# API Specification: VidSafe — AI Video Intelligence & Content Moderation

## Overview

This document defines the API surface for VidSafe. The backend is FastAPI (Python). **API consumers:** (1) **Moderation Dashboard** — web (Next.js); (2) **External Platforms** — via API keys (REST); (3) **Webhook Subscribers** — async result delivery. All use the same versioned APIs; admin-only endpoints are protected by RBAC.

---

## Base and Conventions

- **Base URL:** `https://<api-host>/api/v1` (or per environment).
- **Versioning:** URL path `/api/v1`; breaking changes under `/api/v2`.
- **Auth:** JWT via Supabase Auth (dashboard users) or API key (header `X-API-Key`) for external platforms. RBAC enforced per endpoint.
- **Responses:** JSON; consistent envelope: `{"data": ..., "error": null, "message": "..."}` for success; `{"data": null, "error": {"code": "...", "message": "...", "details": ...}}` for errors.
- **Status codes:** 200 OK, 201 Created, 202 Accepted (async jobs), 400 Bad Request, 401 Unauthorized, 403 Forbidden, 404 Not Found, 429 Too Many Requests, 500 Internal Server Error.
- **Rate limiting:** Per API key/tenant; 429 with `Retry-After` header when exceeded. Default: 100 req/min (Starter), 500 req/min (Pro), custom (Enterprise).
- **Pagination:** Cursor-based for list endpoints; params: `cursor`, `limit` (default 20, max 100). Response includes `next_cursor`.
- **Idempotency:** Support `Idempotency-Key` header for POST endpoints (video submission, webhook config).

---

## 1. Video API (Ingestion & Status)

### Videos

| Method | Path | Description | Auth |
|--------|------|-------------|------|
| POST | `/videos` | Submit video for moderation (file upload or URL) | API key or JWT |
| GET | `/videos` | List videos (filters: status, decision, date range; pagination) | API key or JWT |
| GET | `/videos/{id}` | Get video details (metadata, status, processing progress) | API key or JWT |
| GET | `/videos/{id}/status` | Lightweight status check (processing/analyzed/decided) | API key or JWT |
| DELETE | `/videos/{id}` | Cancel processing or soft-delete video record | JWT (admin) |

#### POST `/videos` — Submit Video

**Request:**
```json
{
  "source_type": "upload | url | s3",
  "url": "https://cdn.example.com/video.mp4",
  "s3_bucket": "my-bucket",
  "s3_key": "videos/abc.mp4",
  "callback_url": "https://platform.example.com/webhooks/vidsafe",
  "priority": "normal | high",
  "metadata": {
    "external_id": "platform-video-123",
    "content_type": "user_generated",
    "uploader_id": "user-456"
  },
  "analysis_config": {
    "frame_rate": 5,
    "enable_ocr": true,
    "enable_face_detection": true,
    "enable_audio": true
  }
}
```
For file upload: use `multipart/form-data` with `file` field + JSON `config` field.

**Response (202 Accepted):**
```json
{
  "data": {
    "id": "vid_abc123",
    "status": "pending",
    "created_at": "2026-03-22T10:00:00Z",
    "estimated_completion_seconds": 45,
    "status_url": "/api/v1/videos/vid_abc123/status",
    "callback_url": "https://platform.example.com/webhooks/vidsafe"
  },
  "error": null,
  "message": "Video submitted for processing"
}
```

#### GET `/videos/{id}` — Video Details

**Response (200):**
```json
{
  "data": {
    "id": "vid_abc123",
    "organization_id": "org_xyz",
    "source_type": "url",
    "source_url": "https://cdn.example.com/video.mp4",
    "status": "decided",
    "duration_seconds": 120,
    "frame_count_analyzed": 600,
    "processing_started_at": "2026-03-22T10:00:05Z",
    "processing_completed_at": "2026-03-22T10:00:48Z",
    "decision": {
      "action": "flag_for_review",
      "confidence": 0.78,
      "categories": ["violence", "hate_speech"],
      "auto_moderated": false
    },
    "metadata": { "external_id": "platform-video-123" },
    "created_at": "2026-03-22T10:00:00Z"
  }
}
```

---

## 2. Moderation Results API

| Method | Path | Description | Auth |
|--------|------|-------------|------|
| GET | `/videos/{id}/results` | Full moderation results (visual + audio + fusion) | API key or JWT |
| GET | `/videos/{id}/results/visual` | Visual analysis results (per-frame detections) | API key or JWT |
| GET | `/videos/{id}/results/audio` | Audio analysis results (transcript + toxicity) | API key or JWT |
| GET | `/videos/{id}/results/evidence` | Evidence artifacts (flagged frames, transcript segments) | API key or JWT |

#### GET `/videos/{id}/results` — Full Results

**Response (200):**
```json
{
  "data": {
    "video_id": "vid_abc123",
    "decision": {
      "action": "flag_for_review",
      "confidence": 0.78,
      "reasoning": "Violence detected in frames 45-52, hate speech in audio at 1:23-1:35"
    },
    "visual": {
      "object_detections": [
        { "frame_index": 45, "timestamp_ms": 9000, "label": "knife", "confidence": 0.89, "bbox": [120, 80, 200, 180] },
        { "frame_index": 48, "timestamp_ms": 9600, "label": "blood", "confidence": 0.72, "bbox": [50, 100, 300, 250] }
      ],
      "nsfw_score": 0.12,
      "face_count_max": 3,
      "ocr_text": ["Subscribe now", "Follow @user"],
      "scene_categories": ["indoor", "dark_lighting"]
    },
    "audio": {
      "transcript": "Full transcription text here...",
      "language": "en",
      "toxicity_segments": [
        { "start_ms": 83000, "end_ms": 95000, "text": "flagged text segment", "toxicity_score": 0.91, "categories": ["hate_speech"] }
      ],
      "overall_toxicity": 0.65,
      "profanity_count": 3
    },
    "policy_version": "policy_v2.1",
    "processed_at": "2026-03-22T10:00:48Z"
  }
}
```

---

## 3. Review Queue API (Moderation Dashboard)

| Method | Path | Description | Auth |
|--------|------|-------------|------|
| GET | `/reviews` | List items in review queue (filters: severity, category, date; pagination) | JWT (moderator+) |
| GET | `/reviews/{id}` | Get review item with full evidence | JWT (moderator+) |
| POST | `/reviews/{id}/decision` | Submit moderation decision | JWT (moderator+) |
| POST | `/reviews/bulk-decision` | Bulk moderation decision (up to 50 items) | JWT (moderator+) |
| GET | `/reviews/stats` | Queue stats (pending count, avg wait time, by category) | JWT (moderator+) |

#### POST `/reviews/{id}/decision` — Submit Decision

**Request:**
```json
{
  "action": "approve | restrict | remove",
  "reasoning": "Content is satirical, not actual violence",
  "categories_override": ["satire"],
  "confidence_override": null
}
```

**Response (200):**
```json
{
  "data": {
    "review_id": "rev_abc123",
    "video_id": "vid_abc123",
    "action": "approve",
    "decided_by": "user_mod456",
    "decided_at": "2026-03-22T11:30:00Z",
    "webhook_delivered": true
  }
}
```

---

## 4. Policy API

| Method | Path | Description | Auth |
|--------|------|-------------|------|
| GET | `/policies` | List moderation policies (active + historical) | JWT (admin) |
| GET | `/policies/{id}` | Get policy details (thresholds, keywords, rules) | JWT (admin) |
| POST | `/policies` | Create new policy version | JWT (admin) |
| PATCH | `/policies/{id}` | Update policy (creates new version) | JWT (admin) |
| POST | `/policies/{id}/activate` | Activate a policy version | JWT (admin) |
| POST | `/policies/{id}/dry-run` | Dry-run policy against recent N videos | JWT (admin) |

#### POST `/policies` — Create Policy

**Request:**
```json
{
  "name": "Standard Moderation v2",
  "thresholds": {
    "nudity": 0.80,
    "violence": 0.60,
    "hate_speech": 0.70,
    "spam": 0.90,
    "self_harm": 0.50
  },
  "auto_moderate_confidence": 0.95,
  "keyword_blocklist": ["banned_word_1", "banned_word_2"],
  "keyword_allowlist": ["medical_term_1"],
  "enabled_categories": ["nudity", "violence", "hate_speech", "spam", "self_harm", "weapons"]
}
```

**Response (201):**
```json
{
  "data": {
    "id": "pol_abc123",
    "version": 2,
    "name": "Standard Moderation v2",
    "status": "draft",
    "created_at": "2026-03-22T10:00:00Z"
  }
}
```

---

## 5. Analytics API

| Method | Path | Description | Auth |
|--------|------|-------------|------|
| GET | `/analytics/dashboard` | Aggregated moderation metrics (volume, categories, decisions) | JWT (admin/lead) |
| GET | `/analytics/trends` | Time-series trends (daily/weekly/monthly) | JWT (admin/lead) |
| GET | `/analytics/moderators` | Per-moderator performance metrics | JWT (admin) |
| GET | `/analytics/costs` | AI inference costs (per model, per day, per tenant) | JWT (admin) |
| GET | `/analytics/false-rates` | False positive/negative rates by category | JWT (admin/lead) |
| GET | `/analytics/usage` | API usage stats (requests, video minutes, by tenant) | API key or JWT |
| GET | `/analytics/export` | Export report (CSV/PDF) | JWT (admin) |

#### GET `/analytics/dashboard`

**Query params:** `period=7d|30d|90d`, `category=all|nudity|violence|...`

**Response (200):**
```json
{
  "data": {
    "period": "7d",
    "total_videos_processed": 12450,
    "total_minutes_processed": 89200,
    "decisions": {
      "approved": 9800,
      "flagged_for_review": 1950,
      "restricted": 480,
      "removed": 220
    },
    "auto_moderated_pct": 68.5,
    "category_breakdown": {
      "nudity": 320,
      "violence": 580,
      "hate_speech": 290,
      "spam": 410,
      "weapons": 50
    },
    "avg_processing_time_seconds": 32,
    "ai_cost_total_usd": 156.80,
    "ai_cost_per_minute_usd": 0.0118
  }
}
```

---

## 6. Organization & Auth API

| Method | Path | Description | Auth |
|--------|------|-------------|------|
| POST | `/auth/login` | Login with email/password (returns JWT) | Public |
| POST | `/auth/signup` | Create account + organization | Public |
| POST | `/auth/refresh` | Refresh JWT token | JWT |
| GET | `/organizations/me` | Get current organization details | JWT |
| PATCH | `/organizations/me` | Update organization settings | JWT (admin) |
| GET | `/organizations/me/members` | List organization members | JWT (admin) |
| POST | `/organizations/me/members` | Invite member (email + role) | JWT (admin) |
| PATCH | `/organizations/me/members/{id}` | Update member role | JWT (admin) |
| DELETE | `/organizations/me/members/{id}` | Remove member | JWT (admin) |

---

## 7. API Key Management

| Method | Path | Description | Auth |
|--------|------|-------------|------|
| GET | `/api-keys` | List API keys (masked) | JWT (admin) |
| POST | `/api-keys` | Create API key (returns raw key once) | JWT (admin) |
| PATCH | `/api-keys/{id}` | Update API key (name, rate limit, status) | JWT (admin) |
| DELETE | `/api-keys/{id}` | Revoke API key | JWT (admin) |

#### POST `/api-keys`

**Request:**
```json
{
  "name": "Production Platform Key",
  "rate_limit_per_minute": 200,
  "allowed_origins": ["https://platform.example.com"],
  "expires_at": "2027-03-22T00:00:00Z"
}
```

**Response (201):**
```json
{
  "data": {
    "id": "key_abc123",
    "name": "Production Platform Key",
    "key": "vs_live_abc123xyz789...",
    "key_prefix": "vs_live_abc1...",
    "created_at": "2026-03-22T10:00:00Z"
  },
  "message": "Store this key securely. It will not be shown again."
}
```

---

## 8. Webhook Configuration

| Method | Path | Description | Auth |
|--------|------|-------------|------|
| GET | `/webhooks` | List webhook endpoints | JWT (admin) |
| POST | `/webhooks` | Register webhook endpoint | JWT (admin) |
| PATCH | `/webhooks/{id}` | Update webhook (URL, events, secret) | JWT (admin) |
| DELETE | `/webhooks/{id}` | Remove webhook endpoint | JWT (admin) |
| GET | `/webhooks/{id}/deliveries` | Delivery history (with status, retries) | JWT (admin) |
| POST | `/webhooks/{id}/test` | Send test event to endpoint | JWT (admin) |

#### Webhook Event Payload (Outbound)

```json
{
  "event": "video.decision_made",
  "timestamp": "2026-03-22T10:00:48Z",
  "data": {
    "video_id": "vid_abc123",
    "external_id": "platform-video-123",
    "decision": {
      "action": "flag_for_review",
      "confidence": 0.78,
      "categories": ["violence", "hate_speech"],
      "auto_moderated": false
    },
    "results_url": "/api/v1/videos/vid_abc123/results"
  }
}
```

**Events:** `video.submitted`, `video.processing`, `video.decision_made`, `video.reviewed`, `video.appeal_submitted`.

**Delivery:** HTTP POST with `X-VidSafe-Signature` header (HMAC-SHA256); retry 3x with exponential backoff on non-2xx.

---

## 9. Notification & Alert API

| Method | Path | Description | Auth |
|--------|------|-------------|------|
| GET | `/alerts/config` | Get alert configuration | JWT (admin) |
| PATCH | `/alerts/config` | Update alert config (Slack URL, email, thresholds) | JWT (admin) |
| GET | `/alerts/history` | List recent alerts sent | JWT (admin/lead) |

---

## 10. Health & Monitoring

| Method | Path | Description | Auth |
|--------|------|-------------|------|
| GET | `/health` | Basic health check (DB, Redis, S3 connectivity) | Public |
| GET | `/health/detailed` | Component-level health (models loaded, queue depth, worker count) | JWT (admin) |
| GET | `/metrics` | Prometheus-compatible metrics endpoint | Internal |

#### GET `/health`

**Response (200):**
```json
{
  "status": "healthy",
  "version": "1.0.0",
  "checks": {
    "database": "ok",
    "redis": "ok",
    "s3": "ok",
    "models_loaded": true,
    "queue_depth": 12,
    "active_workers": 4
  }
}
```

---

## WebSocket Events (Optional — Dashboard Real-Time)

| Event | Direction | Description |
|-------|-----------|-------------|
| `queue.new_item` | Server -> Client | New item added to review queue |
| `queue.item_claimed` | Server -> Client | Another moderator claimed an item |
| `video.status_changed` | Server -> Client | Video processing status update |
| `stats.update` | Server -> Client | Real-time dashboard stats refresh |

**Endpoint:** `WebSocket /ws/dashboard`
**Auth:** JWT token as query param or first message.

---

## Error Responses

All errors follow consistent structure:

```json
{
  "data": null,
  "error": {
    "code": "VIDEO_TOO_LARGE",
    "message": "Video file exceeds maximum size of 5GB",
    "details": {
      "max_size_bytes": 5368709120,
      "received_size_bytes": 6442450944
    }
  }
}
```

### Common Error Codes

| Code | HTTP Status | Description |
|------|-------------|-------------|
| `UNAUTHORIZED` | 401 | Invalid or missing auth token/API key |
| `FORBIDDEN` | 403 | Insufficient permissions for this action |
| `NOT_FOUND` | 404 | Resource not found |
| `RATE_LIMITED` | 429 | Rate limit exceeded |
| `VIDEO_TOO_LARGE` | 400 | Video exceeds max file size |
| `UNSUPPORTED_FORMAT` | 400 | Video format not supported |
| `INVALID_URL` | 400 | Provided video URL is not accessible |
| `PROCESSING_FAILED` | 500 | Video processing pipeline failed |
| `QUOTA_EXCEEDED` | 402 | Monthly video minute quota exceeded |
| `POLICY_NOT_FOUND` | 404 | Referenced policy does not exist |
| `DUPLICATE_SUBMISSION` | 409 | Video already submitted (idempotency) |

---

## References

- **PRD:** docs/PRD.md
- **Architecture:** docs/ARCHITECTURE.md
- **DB schema:** docs/DB_SCHEMA.md
- **Deployment:** docs/DEPLOYMENT.md
