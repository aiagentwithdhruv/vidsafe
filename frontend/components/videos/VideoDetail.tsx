'use client'

import { useState } from 'react'
import { Info, Eye, Mic, GitMerge } from 'lucide-react'
import { Card } from '@/components/ui/Card'
import { DecisionBadge } from '@/components/moderation/DecisionBadge'
import { SeverityBadge } from '@/components/moderation/SeverityBadge'
import { CategoryTagList } from '@/components/moderation/CategoryTag'
import { ConfidenceBar } from '@/components/moderation/ConfidenceBar'
import { EvidenceViewer } from '@/components/reviews/EvidenceViewer'
import { STATUS_COLORS, STATUS_LABELS } from '@/lib/constants'
import {
  cn,
  formatDateTime,
  formatDuration,
  formatFileSize,
  formatProcessingTime,
  formatScore,
} from '@/lib/utils'
import type { Video, VisualAnalysisResult, AudioAnalysisResult, SignalFusionResult, ModerationDecisionRecord } from '@/types'

interface VideoDetailProps {
  video: Video
  visual: VisualAnalysisResult | null
  audio: AudioAnalysisResult | null
  fusion: SignalFusionResult | null
  decision: ModerationDecisionRecord | null
}

type Tab = 'overview' | 'evidence'

function VideoDetail({ video, visual, audio, fusion, decision }: VideoDetailProps) {
  const [tab, setTab] = useState<Tab>('overview')

  const tabs = [
    { id: 'overview' as Tab, label: 'Overview', icon: Info },
    { id: 'evidence' as Tab, label: 'Evidence', icon: Eye },
  ]

  return (
    <div className="space-y-5">
      {/* Header card */}
      <Card>
        <div className="flex items-start justify-between gap-4">
          <div>
            <h2 className="text-lg font-semibold text-text-primary">{video.title}</h2>
            <div className="flex items-center gap-3 mt-2">
              <span
                className={cn(
                  'inline-flex items-center px-2.5 py-0.5 rounded-full text-xs font-medium border',
                  STATUS_COLORS[video.status],
                )}
              >
                {STATUS_LABELS[video.status]}
              </span>
              {decision && <DecisionBadge decision={decision.decision} />}
              {decision && <SeverityBadge severity={decision.severity} />}
            </div>
          </div>
          {decision && (
            <div className="text-right shrink-0">
              <p className="text-xs text-text-muted">AI Confidence</p>
              <p className="text-xl font-bold text-text-primary">
                {formatScore(decision.confidence)}
              </p>
            </div>
          )}
        </div>

        <dl className="mt-4 grid grid-cols-2 sm:grid-cols-4 gap-4">
          {[
            { label: 'Duration', value: formatDuration(video.duration_seconds) },
            { label: 'File Size', value: formatFileSize(video.file_size_bytes) },
            { label: 'Submitted', value: formatDateTime(video.submitted_at) },
            {
              label: 'Completed',
              value: video.completed_at ? formatDateTime(video.completed_at) : '—',
            },
          ].map(({ label, value }) => (
            <div key={label}>
              <dt className="text-xs text-text-muted">{label}</dt>
              <dd className="mt-0.5 text-sm font-medium text-text-primary">{value}</dd>
            </div>
          ))}
        </dl>

        {decision?.categories && decision.categories.length > 0 && (
          <div className="mt-4">
            <p className="text-xs text-text-muted mb-2">Detected Categories</p>
            <CategoryTagList categories={decision.categories} max={6} />
          </div>
        )}
      </Card>

      {/* Tabs */}
      <div className="border-b border-border">
        <div className="flex gap-0">
          {tabs.map((t) => {
            const Icon = t.icon
            return (
              <button
                key={t.id}
                onClick={() => setTab(t.id)}
                className={cn(
                  'flex items-center gap-2 px-4 py-3 text-sm font-medium transition-colors border-b-2 -mb-px',
                  tab === t.id
                    ? 'border-brand text-brand'
                    : 'border-transparent text-text-muted hover:text-text-primary',
                )}
              >
                <Icon className="w-4 h-4" />
                {t.label}
              </button>
            )
          })}
        </div>
      </div>

      {/* Tab content */}
      {tab === 'overview' && (
        <div className="grid grid-cols-1 lg:grid-cols-3 gap-5">
          {/* Visual */}
          <Card title="Visual Analysis" className="col-span-1">
            {visual ? (
              <div className="space-y-3 mt-2">
                <div>
                  <p className="text-xs text-text-muted mb-1">NSFW Score</p>
                  <ConfidenceBar value={visual.max_nsfw_score} size="sm" />
                </div>
                <div>
                  <p className="text-xs text-text-muted mb-1">Violence Score</p>
                  <ConfidenceBar value={visual.max_violence_score} size="sm" />
                </div>
                <div>
                  <p className="text-xs text-text-muted mb-1">Weapon Score</p>
                  <ConfidenceBar value={visual.max_weapon_score} size="sm" />
                </div>
                <dl className="grid grid-cols-2 gap-2 text-xs mt-2">
                  <div>
                    <dt className="text-text-muted">Frames analyzed</dt>
                    <dd className="font-medium">{visual.total_frames_analyzed}</dd>
                  </div>
                  <div>
                    <dt className="text-text-muted">Flagged frames</dt>
                    <dd className="font-medium">{visual.flagged_frames.length}</dd>
                  </div>
                  <div>
                    <dt className="text-text-muted">Faces detected</dt>
                    <dd className="font-medium">{visual.face_presence ? 'Yes' : 'No'}</dd>
                  </div>
                  <div>
                    <dt className="text-text-muted">Processing</dt>
                    <dd className="font-medium">{formatProcessingTime(visual.processing_time_ms)}</dd>
                  </div>
                </dl>
              </div>
            ) : (
              <p className="text-sm text-text-muted mt-2">No visual analysis data</p>
            )}
          </Card>

          {/* Audio */}
          <Card title="Audio Analysis" className="col-span-1">
            {audio ? (
              <div className="space-y-3 mt-2">
                <div>
                  <p className="text-xs text-text-muted mb-1">Toxicity Score</p>
                  <ConfidenceBar value={audio.toxicity_score} size="sm" />
                </div>
                <div>
                  <p className="text-xs text-text-muted mb-1">Profanity Score</p>
                  <ConfidenceBar value={audio.profanity_score} size="sm" />
                </div>
                <div>
                  <p className="text-xs text-text-muted mb-1">Threat Score</p>
                  <ConfidenceBar value={audio.threat_score} size="sm" />
                </div>
                {audio.language && (
                  <p className="text-xs text-text-muted">
                    Language: <span className="font-medium">{audio.language.toUpperCase()}</span>
                  </p>
                )}
              </div>
            ) : (
              <p className="text-sm text-text-muted mt-2">No audio analysis data</p>
            )}
          </Card>

          {/* Fusion */}
          <Card title="Signal Fusion" className="col-span-1">
            {fusion ? (
              <div className="space-y-3 mt-2">
                <div className="grid grid-cols-2 gap-3">
                  <div className="bg-gray-50 rounded-lg p-3 text-center">
                    <p className="text-xs text-text-muted">Overall</p>
                    <p className="text-lg font-bold text-text-primary">{formatScore(fusion.overall_score)}</p>
                  </div>
                  <div className="bg-gray-50 rounded-lg p-3 text-center">
                    <p className="text-xs text-text-muted">Confidence</p>
                    <p className="text-lg font-bold text-text-primary">{formatScore(fusion.confidence)}</p>
                  </div>
                </div>
                <div>
                  <p className="text-xs text-text-muted mb-1">Visual ({Math.round(fusion.visual_weight * 100)}%)</p>
                  <ConfidenceBar value={fusion.visual_score} size="sm" />
                </div>
                <div>
                  <p className="text-xs text-text-muted mb-1">Audio ({Math.round(fusion.audio_weight * 100)}%)</p>
                  <ConfidenceBar value={fusion.audio_score} size="sm" />
                </div>
              </div>
            ) : (
              <p className="text-sm text-text-muted mt-2">No fusion data</p>
            )}
          </Card>
        </div>
      )}

      {tab === 'evidence' && (
        <EvidenceViewer
          visual={visual}
          audio={audio}
          fusion={fusion}
        />
      )}
    </div>
  )
}

export { VideoDetail }
