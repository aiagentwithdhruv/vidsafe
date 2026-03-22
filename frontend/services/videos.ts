import { api } from '@/lib/api'
import type {
  Video,
  VideoListItem,
  PaginatedResponse,
  VisualAnalysisResult,
  AudioAnalysisResult,
  SignalFusionResult,
  ModerationDecisionRecord,
} from '@/types'

export interface SubmitVideoPayload {
  title: string
  source_url?: string
  s3_key?: string
}

export interface VideoResultsResponse {
  visual: VisualAnalysisResult | null
  audio: AudioAnalysisResult | null
  fusion: SignalFusionResult | null
  decision: ModerationDecisionRecord | null
}

export interface VideoListParams {
  page?: number
  per_page?: number
  status?: string
  decision?: string
  search?: string
}

export const videosService = {
  list(params?: VideoListParams): Promise<PaginatedResponse<VideoListItem>> {
    return api.get<PaginatedResponse<VideoListItem>>('/videos', params)
  },

  get(id: string): Promise<Video> {
    return api.get<Video>(`/videos/${id}`)
  },

  getStatus(id: string): Promise<{ status: string; progress: number }> {
    return api.get(`/videos/${id}/status`)
  },

  getResults(id: string): Promise<VideoResultsResponse> {
    return api.get<VideoResultsResponse>(`/videos/${id}/results`)
  },

  submitUrl(payload: SubmitVideoPayload): Promise<Video> {
    return api.post<Video>('/videos', payload)
  },

  submitFile(file: File, title: string): Promise<Video> {
    const formData = new FormData()
    formData.append('file', file)
    formData.append('title', title)
    return api.postForm<Video>('/videos', formData)
  },

  getEvidence(id: string): Promise<{ flagged_frames: unknown[]; transcript_segments: unknown[] }> {
    return api.get(`/videos/${id}/results/evidence`)
  },
}
