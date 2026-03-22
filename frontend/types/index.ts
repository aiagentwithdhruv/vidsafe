// ─── Enums ────────────────────────────────────────────────────────────────────

export type VideoStatus =
  | 'pending'
  | 'ingesting'
  | 'analyzing_visual'
  | 'analyzing_audio'
  | 'fusing'
  | 'completed'
  | 'failed'

export type ModerationDecision = 'approve' | 'flag' | 'restrict' | 'remove'

export type SeverityLevel = 'low' | 'medium' | 'high' | 'critical'

export type ReviewStatus = 'pending' | 'in_review' | 'decided' | 'escalated'

export type UserRole = 'admin' | 'lead' | 'moderator' | 'viewer'

export type PolicyStatus = 'draft' | 'active' | 'archived'

export type WebhookEvent =
  | 'video.completed'
  | 'video.failed'
  | 'decision.made'
  | 'review.assigned'
  | 'review.decided'

export type AlertChannel = 'slack' | 'email' | 'webhook'

export type VideoSource = 'upload' | 'url' | 's3'

// ─── Organization ─────────────────────────────────────────────────────────────

export interface Organization {
  id: string
  name: string
  slug: string
  plan: 'free' | 'starter' | 'pro' | 'enterprise'
  logo_url: string | null
  created_at: string
  updated_at: string
}

// ─── User ─────────────────────────────────────────────────────────────────────

export interface User {
  id: string
  email: string
  full_name: string
  role: UserRole
  organization_id: string
  avatar_url: string | null
  created_at: string
  last_active_at: string | null
}

export interface AuthTokens {
  access_token: string
  token_type: 'bearer'
  expires_in: number
}

// ─── Video ────────────────────────────────────────────────────────────────────

export interface Video {
  id: string
  organization_id: string
  title: string
  source_type: VideoSource
  source_url: string | null
  s3_key: string | null
  duration_seconds: number | null
  file_size_bytes: number | null
  mime_type: string | null
  status: VideoStatus
  submitted_by: string
  submitted_at: string
  completed_at: string | null
  error_message: string | null
}

export interface VideoListItem {
  id: string
  title: string
  status: VideoStatus
  duration_seconds: number | null
  submitted_at: string
  decision: ModerationDecision | null
  severity: SeverityLevel | null
  thumbnail_url: string | null
}

// ─── Moderation Results ───────────────────────────────────────────────────────

export interface DetectionBox {
  x: number
  y: number
  width: number
  height: number
  label: string
  confidence: number
}

export interface FrameAnalysis {
  frame_index: number
  timestamp_seconds: number
  frame_url: string | null
  detections: DetectionBox[]
  nsfw_score: number
  face_count: number
  ocr_text: string | null
}

export interface VisualAnalysisResult {
  id: string
  video_id: string
  total_frames_analyzed: number
  max_nsfw_score: number
  max_violence_score: number
  max_weapon_score: number
  face_presence: boolean
  ocr_text_detected: boolean
  flagged_frames: FrameAnalysis[]
  processing_time_ms: number
  model_version: string
  created_at: string
}

export interface AudioAnalysisResult {
  id: string
  video_id: string
  transcript: string | null
  language: string | null
  toxicity_score: number
  profanity_score: number
  threat_score: number
  categories: ToxicityCategory[]
  processing_time_ms: number
  model_version: string
  created_at: string
}

export interface ToxicityCategory {
  name: string
  score: number
}

export interface SignalFusionResult {
  id: string
  video_id: string
  overall_score: number
  visual_weight: number
  audio_weight: number
  visual_score: number
  audio_score: number
  primary_category: string | null
  all_categories: string[]
  confidence: number
  policy_id: string
  created_at: string
}

// ─── Moderation Decision ──────────────────────────────────────────────────────

export interface ModerationDecisionRecord {
  id: string
  video_id: string
  organization_id: string
  decision: ModerationDecision
  severity: SeverityLevel
  confidence: number
  primary_reason: string
  categories: string[]
  is_automated: boolean
  decided_by: string | null
  decided_at: string
  policy_id: string
  notes: string | null
}

// ─── Review Queue ─────────────────────────────────────────────────────────────

export interface ReviewItem {
  id: string
  video_id: string
  organization_id: string
  status: ReviewStatus
  severity: SeverityLevel
  priority_score: number
  categories: string[]
  assigned_to: string | null
  assigned_at: string | null
  decided_at: string | null
  decision: ModerationDecision | null
  moderator_notes: string | null
  created_at: string
  video: VideoListItem
  fusion_result: SignalFusionResult | null
}

export interface ReviewDecisionPayload {
  decision: ModerationDecision
  notes?: string
}

// ─── Policy ───────────────────────────────────────────────────────────────────

export interface PolicyThresholds {
  nudity_threshold: number
  violence_threshold: number
  weapon_threshold: number
  hate_speech_threshold: number
  toxicity_threshold: number
  profanity_threshold: number
  auto_moderate_confidence: number
}

export interface Policy {
  id: string
  organization_id: string
  name: string
  description: string | null
  status: PolicyStatus
  version: number
  thresholds: PolicyThresholds
  keyword_blocklist: string[]
  keyword_allowlist: string[]
  created_by: string
  activated_at: string | null
  created_at: string
  updated_at: string
}

export interface PolicyDryRunResult {
  video_id: string
  current_decision: ModerationDecision
  new_decision: ModerationDecision
  changed: boolean
  reason: string
}

// ─── Analytics ────────────────────────────────────────────────────────────────

export interface DashboardMetrics {
  total_videos_today: number
  total_videos_today_delta: number
  auto_moderated_today: number
  auto_moderated_rate: number
  pending_reviews: number
  pending_reviews_delta: number
  avg_processing_time_ms: number
  avg_processing_time_delta: number
  ai_cost_today_usd: number
  ai_cost_today_delta: number
  decisions_by_type: Record<ModerationDecision, number>
  top_categories: CategoryBreakdown[]
}

export interface CategoryBreakdown {
  category: string
  count: number
  percentage: number
}

export interface TrendDataPoint {
  date: string
  total: number
  approved: number
  flagged: number
  restricted: number
  removed: number
}

export interface CostBreakdown {
  period_start: string
  period_end: string
  total_usd: number
  whisper_usd: number
  haiku_usd: number
  yolo_usd: number
  breakdown_by_day: Array<{ date: string; cost_usd: number }>
}

export interface AnalyticsData {
  metrics: DashboardMetrics
  trends: TrendDataPoint[]
  costs: CostBreakdown
}

// ─── API Keys ─────────────────────────────────────────────────────────────────

export interface ApiKey {
  id: string
  organization_id: string
  name: string
  key_prefix: string
  key_secret?: string
  scopes: string[]
  is_active: boolean
  last_used_at: string | null
  expires_at: string | null
  created_by: string
  created_at: string
}

// ─── Webhooks ─────────────────────────────────────────────────────────────────

export interface Webhook {
  id: string
  organization_id: string
  url: string
  description: string | null
  events: WebhookEvent[]
  secret: string | null
  is_active: boolean
  failure_count: number
  last_delivery_at: string | null
  last_delivery_status: number | null
  created_at: string
}

export interface WebhookDelivery {
  id: string
  webhook_id: string
  event: WebhookEvent
  payload: Record<string, unknown>
  response_status: number | null
  response_body: string | null
  duration_ms: number | null
  delivered_at: string
  success: boolean
}

// ─── Alerts ───────────────────────────────────────────────────────────────────

export interface AlertConfig {
  id: string
  organization_id: string
  channel: AlertChannel
  destination: string
  severity_threshold: SeverityLevel
  categories: string[] | null
  is_active: boolean
  created_at: string
}

// ─── API Response Wrappers ────────────────────────────────────────────────────

export interface ApiError {
  code: string
  message: string
  details?: Record<string, unknown>
}

export interface ApiResponse<T> {
  data: T | null
  error: ApiError | null
}

export interface PaginatedResponse<T> {
  data: T[]
  total: number
  page: number
  per_page: number
  total_pages: number
}

// ─── Form Types ───────────────────────────────────────────────────────────────

export interface LoginFormData {
  email: string
  password: string
}

export interface SignupFormData {
  email: string
  password: string
  full_name: string
  organization_name: string
}

export interface InviteMemberFormData {
  email: string
  role: UserRole
}
