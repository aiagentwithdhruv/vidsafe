'use client'

import { useState } from 'react'
import { Image as ImageIcon, FileText, BarChart2 } from 'lucide-react'
import { Card } from '@/components/ui/Card'
import { ConfidenceBar } from '@/components/moderation/ConfidenceBar'
import { CategoryTag } from '@/components/moderation/CategoryTag'
import { Skeleton } from '@/components/ui/Skeleton'
import { cn, formatDuration, formatScore } from '@/lib/utils'
import type { VisualAnalysisResult, AudioAnalysisResult, SignalFusionResult } from '@/types'

interface EvidenceViewerProps {
  visual: VisualAnalysisResult | null
  audio: AudioAnalysisResult | null
  fusion: SignalFusionResult | null
  loading?: boolean
}

type Tab = 'frames' | 'transcript' | 'scores'

function EvidenceViewer({ visual, audio, fusion, loading }: EvidenceViewerProps) {
  const [activeTab, setActiveTab] = useState<Tab>('frames')

  const tabs: { id: Tab; label: string; icon: React.ElementType }[] = [
    { id: 'frames', label: 'Flagged Frames', icon: ImageIcon },
    { id: 'transcript', label: 'Transcript', icon: FileText },
    { id: 'scores', label: 'Signal Scores', icon: BarChart2 },
  ]

  if (loading) {
    return (
      <div className="space-y-3">
        <Skeleton className="h-8 w-64" />
        <Skeleton className="h-64 w-full" />
      </div>
    )
  }

  return (
    <Card noPadding>
      {/* Tabs */}
      <div className="flex border-b border-border">
        {tabs.map((tab) => {
          const Icon = tab.icon
          return (
            <button
              key={tab.id}
              onClick={() => setActiveTab(tab.id)}
              className={cn(
                'flex items-center gap-2 px-4 py-3 text-sm font-medium transition-colors border-b-2 -mb-px',
                activeTab === tab.id
                  ? 'border-brand text-brand'
                  : 'border-transparent text-text-muted hover:text-text-primary',
              )}
            >
              <Icon className="w-4 h-4" />
              {tab.label}
            </button>
          )
        })}
      </div>

      {/* Tab Content */}
      <div className="p-5">
        {activeTab === 'frames' && (
          <div>
            {visual?.flagged_frames && visual.flagged_frames.length > 0 ? (
              <div className="grid grid-cols-3 gap-3">
                {visual.flagged_frames.slice(0, 6).map((frame) => (
                  <div
                    key={frame.frame_index}
                    className="relative aspect-video bg-gray-100 rounded-lg overflow-hidden border border-border"
                  >
                    {frame.frame_url ? (
                      // eslint-disable-next-line @next/next/no-img-element
                      <img
                        src={frame.frame_url}
                        alt={`Frame at ${formatDuration(frame.timestamp_seconds)}`}
                        className="w-full h-full object-cover"
                      />
                    ) : (
                      <div className="w-full h-full flex items-center justify-center">
                        <ImageIcon className="w-6 h-6 text-text-muted" />
                      </div>
                    )}
                    <div className="absolute bottom-0 left-0 right-0 bg-black/60 px-2 py-1">
                      <span className="text-xs text-white font-medium">
                        {formatDuration(frame.timestamp_seconds)}
                      </span>
                    </div>
                  </div>
                ))}
              </div>
            ) : (
              <p className="text-sm text-text-muted text-center py-8">
                No flagged frames detected
              </p>
            )}
            {visual && (
              <div className="mt-4 grid grid-cols-2 gap-4">
                <div>
                  <p className="text-xs text-text-muted mb-1">Max NSFW Score</p>
                  <ConfidenceBar value={visual.max_nsfw_score} size="sm" />
                </div>
                <div>
                  <p className="text-xs text-text-muted mb-1">Max Violence Score</p>
                  <ConfidenceBar value={visual.max_violence_score} size="sm" />
                </div>
              </div>
            )}
          </div>
        )}

        {activeTab === 'transcript' && (
          <div>
            {audio?.transcript ? (
              <div className="space-y-3">
                <div className="bg-gray-50 rounded-lg p-4 max-h-64 overflow-y-auto">
                  <p className="text-sm text-text-primary leading-relaxed whitespace-pre-wrap">
                    {audio.transcript}
                  </p>
                </div>
                {audio.language && (
                  <p className="text-xs text-text-muted">
                    Language detected: <strong>{audio.language.toUpperCase()}</strong>
                  </p>
                )}
                <div className="grid grid-cols-2 gap-4 mt-3">
                  <div>
                    <p className="text-xs text-text-muted mb-1">Toxicity Score</p>
                    <ConfidenceBar value={audio.toxicity_score} size="sm" />
                  </div>
                  <div>
                    <p className="text-xs text-text-muted mb-1">Profanity Score</p>
                    <ConfidenceBar value={audio.profanity_score} size="sm" />
                  </div>
                </div>
                {audio.categories.length > 0 && (
                  <div>
                    <p className="text-xs text-text-muted mb-2">Detected Categories</p>
                    <div className="flex flex-wrap gap-1">
                      {audio.categories.map((cat) => (
                        <CategoryTag key={cat.name} category={cat.name} />
                      ))}
                    </div>
                  </div>
                )}
              </div>
            ) : (
              <p className="text-sm text-text-muted text-center py-8">
                No transcript available
              </p>
            )}
          </div>
        )}

        {activeTab === 'scores' && (
          <div>
            {fusion ? (
              <div className="space-y-4">
                <div className="grid grid-cols-2 gap-4">
                  <div className="bg-gray-50 rounded-lg p-3">
                    <p className="text-xs text-text-muted mb-1">Overall Score</p>
                    <p className="text-xl font-bold text-text-primary">
                      {formatScore(fusion.overall_score)}
                    </p>
                  </div>
                  <div className="bg-gray-50 rounded-lg p-3">
                    <p className="text-xs text-text-muted mb-1">Confidence</p>
                    <p className="text-xl font-bold text-text-primary">
                      {formatScore(fusion.confidence)}
                    </p>
                  </div>
                </div>
                <div className="space-y-3">
                  <div>
                    <p className="text-xs text-text-muted mb-1">Visual Signal ({Math.round(fusion.visual_weight * 100)}% weight)</p>
                    <ConfidenceBar value={fusion.visual_score} />
                  </div>
                  <div>
                    <p className="text-xs text-text-muted mb-1">Audio Signal ({Math.round(fusion.audio_weight * 100)}% weight)</p>
                    <ConfidenceBar value={fusion.audio_score} />
                  </div>
                </div>
                {fusion.all_categories.length > 0 && (
                  <div>
                    <p className="text-xs text-text-muted mb-2">All Detected Categories</p>
                    <div className="flex flex-wrap gap-1">
                      {fusion.all_categories.map((cat) => (
                        <CategoryTag key={cat} category={cat} />
                      ))}
                    </div>
                  </div>
                )}
              </div>
            ) : (
              <p className="text-sm text-text-muted text-center py-8">
                Signal fusion data not available
              </p>
            )}
          </div>
        )}
      </div>
    </Card>
  )
}

export { EvidenceViewer }
