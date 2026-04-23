import { useQuery } from '@tanstack/react-query'
import { useParams, Link } from 'react-router'
import { lazy, Suspense } from 'react'
import { apiFetch } from '../lib/api'
import type { SessionDetail, DmsEvent, MinuteAggregation } from '../types/api'

// Lazy load Recharts (heavy library) — Vercel best practice: bundle-dynamic-imports
const AttentionChart = lazy(() => import('../components/charts/AttentionChart'))

function formatDate(epoch: number): string {
  return new Date(epoch * 1000).toLocaleString()
}

export function SessionDetailPage() {
  const { sessionId } = useParams<{ sessionId: string }>()

  // Parallel fetches — Vercel best practice: async-parallel
  const { data: session, isLoading: loadingSession } = useQuery({
    queryKey: ['session', sessionId],
    queryFn: () => apiFetch<SessionDetail>(`/api/v1/sessions/${sessionId}`),
  })

  const { data: events } = useQuery({
    queryKey: ['session-events', sessionId],
    queryFn: () => apiFetch<DmsEvent[]>(`/api/v1/sessions/${sessionId}/events`),
  })

  const { data: analytics } = useQuery({
    queryKey: ['session-analytics', sessionId],
    queryFn: () => apiFetch<MinuteAggregation[]>(`/api/v1/sessions/${sessionId}/analytics`),
  })

  if (loadingSession) {
    return <div className="h-96 rounded-xl bg-[var(--color-bg-card)] animate-pulse" />
  }

  if (!session) {
    return <p className="text-[var(--color-danger)]">Session not found</p>
  }

  const duration = session.total_duration_s
    ? `${Math.floor(session.total_duration_s / 60)}m`
    : 'Active'

  return (
    <div>
      <Link to="/" className="text-sm text-[var(--color-info)] hover:underline mb-4 inline-block py-1">← Back to Sessions</Link>

      <div className="bg-[var(--color-bg-card)] rounded-2xl border border-[var(--color-border)] p-4 md:p-6 mb-4 md:mb-6">
        <h1 className="font-[var(--font-display)] text-lg md:text-xl font-bold">{formatDate(session.started_at)}</h1>
        <div className="flex flex-wrap gap-3 md:gap-6 mt-3 text-sm text-[var(--color-text-secondary)]">
          <span>Duration: {duration}</span>
          <span>Events: {session.event_count}</span>
          <span className={`capitalize ${session.status === 'active' ? 'text-[var(--color-safe)]' : ''}`}>
            {session.status}
          </span>
        </div>
      </div>

      {/* Attention Chart */}
      {analytics && analytics.length > 0 && (
        <div className="bg-[var(--color-bg-card)] rounded-2xl border border-[var(--color-border)] p-4 md:p-6 mb-4 md:mb-6">
          <h2 className="font-[var(--font-display)] text-sm font-semibold uppercase tracking-wider text-[var(--color-text-muted)] mb-4">
            Attention Over Session
          </h2>
          <Suspense fallback={<div className="h-64 animate-pulse bg-[var(--color-bg-hover)] rounded-xl" />}>
            <AttentionChart data={analytics} />
          </Suspense>
        </div>
      )}

      {/* Events */}
      <div className="bg-[var(--color-bg-card)] rounded-2xl border border-[var(--color-border)] p-4 md:p-6">
        <h2 className="font-[var(--font-display)] text-sm font-semibold uppercase tracking-wider text-[var(--color-text-muted)] mb-4">
          Events ({events?.length ?? 0})
        </h2>
        {events && events.length > 0 ? (
          <div className="space-y-2">
            {events.map(event => (
              <div key={event.event_id} className="flex items-center gap-3 py-2 border-b border-[var(--color-border)] last:border-0">
                <span className={`w-2 h-2 rounded-full ${
                  event.level === 'critical' ? 'bg-[var(--color-danger)]' :
                  event.level === 'warning' ? 'bg-[var(--color-warning)]' :
                  'bg-[var(--color-info)]'
                }`} />
                <span className="text-sm font-medium capitalize">{event.event_type}</span>
                <span className="text-xs text-[var(--color-text-muted)] ml-auto">
                  {new Date(event.timestamp_ms).toLocaleTimeString()}
                </span>
              </div>
            ))}
          </div>
        ) : (
          <p className="text-sm text-[var(--color-text-muted)]">No events in this session</p>
        )}
      </div>
    </div>
  )
}
