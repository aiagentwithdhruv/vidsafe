'use client'

import { useState, useEffect } from 'react'
import { useParams, useRouter } from 'next/navigation'
import { ArrowLeft, Save, Play } from 'lucide-react'
import { Header } from '@/components/layout/Header'
import { Card } from '@/components/ui/Card'
import { Button } from '@/components/ui/Button'
import { Input, Textarea } from '@/components/ui/Input'
import { Badge } from '@/components/ui/Badge'
import { SkeletonCard } from '@/components/ui/Skeleton'
import { usePolicy } from '@/hooks/usePolicies'
import type { PolicyThresholds } from '@/types'

interface ThresholdSliderProps {
  label: string
  description: string
  value: number
  onChange: (v: number) => void
}

function ThresholdSlider({ label, description, value, onChange }: ThresholdSliderProps) {
  const percent = Math.round(value * 100)
  const color =
    percent >= 85
      ? 'text-error'
      : percent >= 65
        ? 'text-warning'
        : 'text-success'

  return (
    <div className="space-y-2">
      <div className="flex items-start justify-between">
        <div>
          <p className="text-sm font-medium text-text-primary">{label}</p>
          <p className="text-xs text-text-muted">{description}</p>
        </div>
        <span className={`text-sm font-bold tabular-nums ${color}`}>{percent}%</span>
      </div>
      <input
        type="range"
        min={0}
        max={100}
        value={percent}
        onChange={(e) => onChange(Number(e.target.value) / 100)}
        className="w-full h-2 rounded-full appearance-none bg-gray-200 cursor-pointer accent-brand"
      />
      <div className="flex justify-between text-xs text-text-muted">
        <span>0% (strict)</span>
        <span>100% (permissive)</span>
      </div>
    </div>
  )
}

export default function PolicyEditorPage() {
  const { id } = useParams<{ id: string }>()
  const router = useRouter()
  const { policy, loading, error, saving, activating, update, activate } = usePolicy(id)

  const [thresholds, setThresholds] = useState<PolicyThresholds | null>(null)
  const [blocklist, setBlocklist] = useState('')
  const [name, setName] = useState('')
  const [description, setDescription] = useState('')

  useEffect(() => {
    if (policy) {
      setThresholds(policy.thresholds)
      setBlocklist(policy.keyword_blocklist.join('\n'))
      setName(policy.name)
      setDescription(policy.description ?? '')
    }
  }, [policy])

  function setThreshold(key: keyof PolicyThresholds) {
    return (value: number) =>
      setThresholds((prev) => prev ? { ...prev, [key]: value } : prev)
  }

  async function handleSave() {
    if (!thresholds) return
    await update({
      name,
      description,
      thresholds,
      keyword_blocklist: blocklist
        .split('\n')
        .map((s) => s.trim())
        .filter(Boolean),
    })
  }

  if (loading || !thresholds) {
    return (
      <div className="flex flex-col flex-1">
        <Header title="Loading policy..." />
        <div className="p-6 space-y-4">
          {Array.from({ length: 3 }).map((_, i) => <SkeletonCard key={i} />)}
        </div>
      </div>
    )
  }

  if (error || !policy) {
    return (
      <div className="flex flex-col flex-1">
        <Header title="Policy not found" />
        <div className="p-6">
          <p className="text-sm text-error">{error ?? 'Policy not found'}</p>
        </div>
      </div>
    )
  }

  return (
    <div className="flex flex-col flex-1">
      <Header
        title={policy.name}
        description={`Version ${policy.version} — ${policy.status}`}
        action={
          <div className="flex items-center gap-2">
            {policy.status !== 'active' && (
              <Button
                variant="secondary"
                size="sm"
                loading={activating}
                onClick={activate}
              >
                <Play className="w-3.5 h-3.5" />
                Activate
              </Button>
            )}
            <Button size="sm" loading={saving} onClick={handleSave}>
              <Save className="w-3.5 h-3.5" />
              Save
            </Button>
          </div>
        }
      />

      <div className="flex-1 p-6 space-y-5 max-w-3xl">
        <button
          onClick={() => router.back()}
          className="flex items-center gap-2 text-sm text-text-muted hover:text-text-primary transition-colors"
        >
          <ArrowLeft className="w-4 h-4" />
          Back to policies
        </button>

        {/* Status Banner */}
        {policy.status === 'active' && (
          <div className="p-3 rounded-lg bg-green-50 border border-green-200 flex items-center gap-2">
            <Badge variant="success" dot>Active</Badge>
            <span className="text-sm text-success">This policy is currently active and applied to all new videos.</span>
          </div>
        )}

        {/* Basic Info */}
        <Card title="Policy Info">
          <div className="mt-4 space-y-4">
            <Input
              label="Policy name"
              value={name}
              onChange={(e) => setName(e.target.value)}
            />
            <Textarea
              label="Description (optional)"
              value={description}
              onChange={(e) => setDescription(e.target.value)}
              placeholder="Describe what this policy enforces..."
            />
          </div>
        </Card>

        {/* Visual Thresholds */}
        <Card title="Visual Thresholds" description="Content detected via YOLO, NSFW classifier, and MediaPipe">
          <div className="mt-4 space-y-6">
            <ThresholdSlider
              label="Nudity / NSFW"
              description="Threshold above which content is flagged as NSFW"
              value={thresholds.nudity_threshold}
              onChange={setThreshold('nudity_threshold')}
            />
            <ThresholdSlider
              label="Violence"
              description="Threshold for violent content detection"
              value={thresholds.violence_threshold}
              onChange={setThreshold('violence_threshold')}
            />
            <ThresholdSlider
              label="Weapons"
              description="Threshold for weapon detection"
              value={thresholds.weapon_threshold}
              onChange={setThreshold('weapon_threshold')}
            />
          </div>
        </Card>

        {/* Audio Thresholds */}
        <Card title="Audio Thresholds" description="Content detected via Whisper + Haiku toxicity classification">
          <div className="mt-4 space-y-6">
            <ThresholdSlider
              label="Hate Speech"
              description="Threshold for hate speech and discriminatory content"
              value={thresholds.hate_speech_threshold}
              onChange={setThreshold('hate_speech_threshold')}
            />
            <ThresholdSlider
              label="Toxicity"
              description="General toxicity threshold (insults, harassment)"
              value={thresholds.toxicity_threshold}
              onChange={setThreshold('toxicity_threshold')}
            />
            <ThresholdSlider
              label="Profanity"
              description="Profanity and explicit language threshold"
              value={thresholds.profanity_threshold}
              onChange={setThreshold('profanity_threshold')}
            />
          </div>
        </Card>

        {/* Auto-Moderation */}
        <Card title="Auto-Moderation" description="Videos above this confidence are auto-moderated without human review">
          <div className="mt-4">
            <ThresholdSlider
              label="Auto-moderate confidence"
              description="AI confidence required to skip human review queue"
              value={thresholds.auto_moderate_confidence}
              onChange={setThreshold('auto_moderate_confidence')}
            />
          </div>
        </Card>

        {/* Keyword Blocklist */}
        <Card title="Keyword Blocklist" description="One keyword or phrase per line — exact match in transcript">
          <div className="mt-4">
            <Textarea
              value={blocklist}
              onChange={(e) => setBlocklist(e.target.value)}
              placeholder="Enter keywords, one per line..."
              rows={6}
              hint={`${blocklist.split('\n').filter((s) => s.trim()).length} keywords`}
            />
          </div>
        </Card>

        {/* Save */}
        <div className="flex items-center gap-3">
          <Button loading={saving} onClick={handleSave} size="lg">
            <Save className="w-4 h-4" />
            Save Changes
          </Button>
          {policy.status !== 'active' && (
            <Button
              variant="secondary"
              size="lg"
              loading={activating}
              onClick={activate}
            >
              <Play className="w-4 h-4" />
              Activate Policy
            </Button>
          )}
        </div>
      </div>
    </div>
  )
}
