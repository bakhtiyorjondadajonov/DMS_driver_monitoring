import { useState, useMemo } from 'react'
import { useQuery, useMutation, useQueryClient } from '@tanstack/react-query'
import { apiFetch } from '../lib/api'
import type { DmsEvent, AlertClassifyResult } from '../types/api'

// --- SVG Icons ---
function IconShield({ className }: { className?: string }) {
  return (
    <svg className={className} viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round">
      <path d="M12 22s8-4 8-10V5l-8-3-8 3v7c0 6 8 10 8 10z" />
    </svg>
  )
}
function IconAlertTriangle({ className }: { className?: string }) {
  return (
    <svg className={className} viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round">
      <path d="m21.73 18-8-14a2 2 0 0 0-3.48 0l-8 14A2 2 0 0 0 4 21h16a2 2 0 0 0 1.73-3Z" />
      <line x1="12" y1="9" x2="12" y2="13" /><line x1="12" y1="17" x2="12.01" y2="17" />
    </svg>
  )
}
function IconZap({ className }: { className?: string }) {
  return (
    <svg className={className} viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round">
      <polygon points="13 2 3 14 12 14 11 22 21 10 12 10 13 2" />
    </svg>
  )
}
function IconEyeOff({ className }: { className?: string }) {
  return (
    <svg className={className} viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round">
      <path d="M17.94 17.94A10.07 10.07 0 0 1 12 20c-7 0-11-8-11-8a18.45 18.45 0 0 1 5.06-5.94" />
      <path d="M9.9 4.24A9.12 9.12 0 0 1 12 4c7 0 11 8 11 8a18.5 18.5 0 0 1-2.16 3.19" />
      <line x1="1" y1="1" x2="23" y2="23" />
    </svg>
  )
}
function IconUserPlus({ className }: { className?: string }) {
  return (
    <svg className={className} viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round">
      <path d="M16 21v-2a4 4 0 0 0-4-4H5a4 4 0 0 0-4 4v2" />
      <circle cx="8.5" cy="7" r="4" /><line x1="20" y1="8" x2="20" y2="14" /><line x1="23" y1="11" x2="17" y2="11" />
    </svg>
  )
}
function IconUserX({ className }: { className?: string }) {
  return (
    <svg className={className} viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round">
      <path d="M16 21v-2a4 4 0 0 0-4-4H5a4 4 0 0 0-4 4v2" />
      <circle cx="8.5" cy="7" r="4" /><line x1="18" y1="8" x2="23" y2="13" /><line x1="23" y1="8" x2="18" y2="13" />
    </svg>
  )
}
function IconX({ className }: { className?: string }) {
  return (
    <svg className={className} viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round">
      <line x1="18" y1="6" x2="6" y2="18" /><line x1="6" y1="6" x2="18" y2="18" />
    </svg>
  )
}
function IconCheck({ className }: { className?: string }) {
  return (
    <svg className={className} viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2.5" strokeLinecap="round" strokeLinejoin="round">
      <polyline points="20 6 9 17 4 12" />
    </svg>
  )
}

// --- Alert config ---
const ALERT_CONFIG: Record<string, {
  icon: typeof IconAlertTriangle
  label: string
  color: string
  bgColor: string
  borderColor: string
}> = {
  microsleep: {
    icon: IconZap,
    label: 'Microsleep',
    color: 'var(--color-danger)',
    bgColor: 'var(--color-danger-bg)',
    borderColor: 'var(--color-danger)',
  },
  drowsy: {
    icon: IconEyeOff,
    label: 'Drowsy',
    color: 'var(--color-warning)',
    bgColor: 'var(--color-warning-bg)',
    borderColor: 'var(--color-warning)',
  },
  distracted: {
    icon: IconAlertTriangle,
    label: 'Distracted',
    color: 'var(--color-distracted)',
    bgColor: 'var(--color-distracted-bg)',
    borderColor: 'var(--color-distracted)',
  },
  normal: {
    icon: IconShield,
    label: 'Normal',
    color: 'var(--color-info)',
    bgColor: 'var(--color-info-bg)',
    borderColor: 'var(--color-border)',
  },
}

function getAlertConfig(eventType: string) {
  return ALERT_CONFIG[eventType] ?? ALERT_CONFIG.normal
}

function formatTime(ms: number): string {
  const d = new Date(ms)
  if (d.getFullYear() < 2000) return 'Unknown time'
  return d.toLocaleString(undefined, {
    month: 'short', day: 'numeric', hour: '2-digit', minute: '2-digit', second: '2-digit',
  })
}

function formatTimeAgo(ms: number): string {
  const diff = Date.now() - ms
  if (diff < 0 || ms < 1e10) return ''
  const secs = Math.floor(diff / 1000)
  if (secs < 60) return `${secs}s ago`
  const mins = Math.floor(secs / 60)
  if (mins < 60) return `${mins}m ago`
  const hrs = Math.floor(mins / 60)
  if (hrs < 24) return `${hrs}h ago`
  return `${Math.floor(hrs / 24)}d ago`
}

// --- Mini bar chart ---
function AlertFrequencyChart({ alerts }: { alerts: DmsEvent[] }) {
  const bars = useMemo(() => {
    // Group alerts into 5-minute buckets over the last hour
    const now = Date.now()
    const bucketCount = 12
    const bucketMs = 5 * 60 * 1000
    const buckets = Array.from({ length: bucketCount }, () => ({
      critical: 0, warning: 0, info: 0,
    }))

    for (const a of alerts) {
      const age = now - a.timestamp_ms
      if (age < 0 || age > bucketCount * bucketMs) continue
      const idx = Math.min(bucketCount - 1, Math.floor(age / bucketMs))
      const bucket = buckets[bucketCount - 1 - idx]
      if (a.level === 'critical') bucket.critical++
      else if (a.level === 'warning') bucket.warning++
      else bucket.info++
    }

    const maxVal = Math.max(1, ...buckets.map(b => b.critical + b.warning + b.info))
    return { buckets, maxVal }
  }, [alerts])

  return (
    <div className="bg-[var(--color-bg-card)] rounded-xl border border-[var(--color-border)] p-3 md:p-4 mb-4 md:mb-6">
      <div className="flex items-center justify-between mb-3">
        <h3 className="text-sm font-medium text-[var(--color-text-secondary)]">Alert Frequency</h3>
        <span className="text-[10px] text-[var(--color-text-muted)]">Last 60 min</span>
      </div>
      <div className="flex items-end gap-1 h-16">
        {bars.buckets.map((b, i) => {
          const total = b.critical + b.warning + b.info
          const pct = (total / bars.maxVal) * 100
          return (
            <div key={i} className="flex-1 flex flex-col justify-end h-full">
              <div
                className="rounded-t transition-all duration-300"
                style={{
                  height: `${Math.max(pct, total > 0 ? 8 : 2)}%`,
                  backgroundColor: b.critical > 0
                    ? 'var(--color-danger)'
                    : b.warning > 0
                      ? 'var(--color-warning)'
                      : total > 0
                        ? 'var(--color-info)'
                        : 'var(--color-border)',
                  opacity: total > 0 ? 1 : 0.3,
                }}
              />
            </div>
          )
        })}
      </div>
      <div className="flex justify-between mt-1">
        <span className="text-[9px] text-[var(--color-text-muted)]">60m ago</span>
        <span className="text-[9px] text-[var(--color-text-muted)]">Now</span>
      </div>
    </div>
  )
}

// --- Stats summary ---
function AlertStats({ alerts }: { alerts: DmsEvent[] }) {
  const stats = useMemo(() => {
    let critical = 0, warning = 0, total = 0
    for (const a of alerts) {
      total++
      if (a.level === 'critical') critical++
      else if (a.level === 'warning') warning++
    }
    return { critical, warning, total }
  }, [alerts])

  return (
    <div className="grid grid-cols-3 gap-2 sm:gap-3 mb-4 md:mb-6">
      <div className="bg-[var(--color-bg-card)] rounded-xl border border-[var(--color-border)] p-3 md:p-4 text-center">
        <p className="text-xl md:text-2xl font-bold font-[var(--font-display)] text-[var(--color-text-primary)]">{stats.total}</p>
        <p className="text-[10px] md:text-[11px] text-[var(--color-text-muted)] mt-1">Total</p>
      </div>
      <div className="bg-[var(--color-bg-card)] rounded-xl border border-[var(--color-danger)]/20 p-3 md:p-4 text-center">
        <p className="text-xl md:text-2xl font-bold font-[var(--font-display)] text-[var(--color-danger)]">{stats.critical}</p>
        <p className="text-[10px] md:text-[11px] text-[var(--color-text-muted)] mt-1">Critical</p>
      </div>
      <div className="bg-[var(--color-bg-card)] rounded-xl border border-[var(--color-warning)]/20 p-3 md:p-4 text-center">
        <p className="text-xl md:text-2xl font-bold font-[var(--font-display)] text-[var(--color-warning)]">{stats.warning}</p>
        <p className="text-[10px] md:text-[11px] text-[var(--color-text-muted)] mt-1">Warnings</p>
      </div>
    </div>
  )
}

// --- Main Page ---
export function AlertsPage() {
  const queryClient = useQueryClient()
  const [classifyingId, setClassifyingId] = useState<number | null>(null)
  const [friendName, setFriendName] = useState('')

  const { data: alerts, isLoading } = useQuery({
    queryKey: ['alerts'],
    queryFn: () => apiFetch<DmsEvent[]>('/api/v1/alerts'),
    refetchInterval: 10_000,
  })

  const classifyMutation = useMutation({
    mutationFn: ({ eventId, action, name }: { eventId: number; action: string; name?: string }) =>
      apiFetch<AlertClassifyResult>(`/api/v1/alerts/${eventId}/classify`, {
        method: 'POST',
        body: JSON.stringify({ action, name }),
      }),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ['alerts'] })
      setClassifyingId(null)
      setFriendName('')
    },
  })

  if (isLoading) {
    return (
      <div className="space-y-4">
        <h1 className="font-[var(--font-display)] text-2xl font-bold">Alerts</h1>
        {[1, 2, 3].map(i => <div key={i} className="h-28 rounded-xl bg-[var(--color-bg-card)] animate-pulse" />)}
      </div>
    )
  }

  const alertList = alerts ?? []

  return (
    <div>
      <div className="flex items-center justify-between mb-6">
        <div className="flex items-center gap-3">
          <div className="w-9 h-9 rounded-lg bg-[var(--color-danger-bg)] flex items-center justify-center">
            <IconAlertTriangle className="w-5 h-5 text-[var(--color-danger)]" />
          </div>
          <div>
            <h1 className="font-[var(--font-display)] text-xl md:text-2xl font-bold">Alerts</h1>
            <p className="text-[11px] md:text-xs text-[var(--color-text-muted)]">Safety events and unknown drivers</p>
          </div>
        </div>
        {alertList.length > 0 && (
          <span className="text-xs text-[var(--color-text-muted)] bg-[var(--color-bg-card)] px-3 py-1.5 rounded-full border border-[var(--color-border)]">
            {alertList.length} alert{alertList.length !== 1 ? 's' : ''}
          </span>
        )}
      </div>

      {alertList.length === 0 ? (
        <div className="text-center py-20 bg-[var(--color-bg-card)] rounded-2xl border border-[var(--color-border)]">
          <div className="w-14 h-14 mx-auto mb-4 rounded-full bg-[var(--color-safe-bg)] flex items-center justify-center">
            <IconShield className="w-7 h-7 text-[var(--color-safe)]" />
          </div>
          <p className="text-[var(--color-safe)] font-semibold">All Clear</p>
          <p className="text-sm text-[var(--color-text-muted)] mt-1">No safety alerts to review</p>
        </div>
      ) : (
        <>
          <AlertStats alerts={alertList} />
          <AlertFrequencyChart alerts={alertList} />

          <div className="space-y-3">
            {alertList.map((alert, i) => {
              const config = getAlertConfig(alert.event_type)
              const AlertIcon = config.icon

              return (
                <div
                  key={alert.event_id}
                  className="card-reveal bg-[var(--color-bg-card)] rounded-xl border p-3 md:p-4"
                  style={{
                    borderColor: config.borderColor,
                    animationDelay: `${i * 50}ms`,
                  }}
                >
                  <div className="flex items-start gap-3">
                    {/* Thumbnail or icon */}
                    {alert.thumbnail_url ? (
                      <img
                        src={alert.thumbnail_url}
                        alt="Driver"
                        className="w-11 h-11 md:w-14 md:h-14 rounded-lg object-cover border border-[var(--color-border)] flex-shrink-0"
                      />
                    ) : (
                      <div
                        className="w-10 h-10 rounded-lg flex items-center justify-center flex-shrink-0"
                        style={{ backgroundColor: config.bgColor, color: config.color }}
                      >
                        <AlertIcon className="w-5 h-5" />
                      </div>
                    )}

                    <div className="flex-1 min-w-0">
                      {/* Header row */}
                      <div className="flex items-center gap-2 mb-1">
                        <span
                          className="text-[11px] font-semibold uppercase tracking-wider px-2.5 py-0.5 rounded-full"
                          style={{
                            backgroundColor: config.bgColor,
                            color: config.color,
                          }}
                        >
                          {config.label}
                        </span>
                        <span className="text-[10px] text-[var(--color-text-muted)]">
                          {formatTimeAgo(alert.timestamp_ms)}
                        </span>
                      </div>

                      {/* Timestamp */}
                      <p className="text-xs text-[var(--color-text-muted)] mb-2">
                        {formatTime(alert.timestamp_ms)}
                      </p>

                      {/* Actions */}
                      {classifyingId === alert.event_id ? (
                        <div className="flex items-center gap-2">
                          <input
                            type="text"
                            value={friendName}
                            onChange={e => setFriendName(e.target.value)}
                            placeholder="Enter name"
                            autoFocus
                            onKeyDown={e => {
                              if (e.key === 'Enter' && friendName) {
                                classifyMutation.mutate({ eventId: alert.event_id, action: 'enroll_as_friend', name: friendName })
                              }
                            }}
                            className="flex-1 px-3 py-1.5 text-sm bg-[var(--color-bg-primary)] border border-[var(--color-border)] rounded-lg focus:outline-none focus:border-[var(--color-info)]"
                          />
                          <button
                            onClick={() => classifyMutation.mutate({ eventId: alert.event_id, action: 'enroll_as_friend', name: friendName })}
                            disabled={!friendName || classifyMutation.isPending}
                            className="p-1.5 rounded-lg bg-[var(--color-safe)] text-white disabled:opacity-40 hover:brightness-110 transition-all"
                          >
                            <IconCheck className="w-4 h-4" />
                          </button>
                          <button
                            onClick={() => setClassifyingId(null)}
                            className="p-1.5 rounded-lg text-[var(--color-text-muted)] hover:bg-[var(--color-bg-hover)] transition-colors"
                          >
                            <IconX className="w-4 h-4" />
                          </button>
                        </div>
                      ) : (
                        <div className="flex flex-wrap gap-2">
                          <button
                            onClick={() => setClassifyingId(alert.event_id)}
                            className="inline-flex items-center gap-1.5 px-3 py-2 md:py-1.5 text-xs font-medium rounded-lg transition-all hover:brightness-125"
                            style={{ backgroundColor: 'var(--color-safe-bg)', color: 'var(--color-safe)' }}
                          >
                            <IconUserPlus className="w-3.5 h-3.5" />
                            Enroll
                          </button>
                          <button
                            onClick={() => classifyMutation.mutate({ eventId: alert.event_id, action: 'mark_stranger' })}
                            className="inline-flex items-center gap-1.5 px-3 py-2 md:py-1.5 text-xs font-medium rounded-lg transition-all hover:brightness-125"
                            style={{ backgroundColor: 'var(--color-danger-bg)', color: 'var(--color-danger)' }}
                          >
                            <IconUserX className="w-3.5 h-3.5" />
                            Stranger
                          </button>
                          <button
                            onClick={() => classifyMutation.mutate({ eventId: alert.event_id, action: 'dismiss' })}
                            className="inline-flex items-center gap-1.5 px-3 py-2 md:py-1.5 text-xs text-[var(--color-text-muted)] hover:text-[var(--color-text-primary)] hover:bg-[var(--color-bg-hover)] rounded-lg transition-all"
                          >
                            <IconX className="w-3.5 h-3.5" />
                            Dismiss
                          </button>
                        </div>
                      )}
                    </div>
                  </div>
                </div>
              )
            })}
          </div>
        </>
      )}
    </div>
  )
}
