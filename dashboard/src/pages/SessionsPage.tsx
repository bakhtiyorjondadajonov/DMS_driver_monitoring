import { useQuery } from '@tanstack/react-query'
import { Link } from 'react-router'
import { apiFetch } from '../lib/api'
import type { PaginatedResponse, Session } from '../types/api'

function formatDate(epoch: number): string {
  return new Date(epoch * 1000).toLocaleString()
}

function formatDuration(seconds: number | null): string {
  if (!seconds) return 'Active'
  const mins = Math.floor(seconds / 60)
  if (mins < 60) return `${mins}m`
  const hrs = Math.floor(mins / 60)
  return `${hrs}h ${mins % 60}m`
}

export function SessionsPage() {
  const { data, isLoading, error } = useQuery({
    queryKey: ['sessions'],
    queryFn: () => apiFetch<PaginatedResponse<Session>>('/api/v1/sessions'),
    refetchInterval: 10_000,
  })

  if (isLoading) {
    return (
      <div className="space-y-4">
        <h1 className="font-[var(--font-display)] text-2xl font-bold">Sessions</h1>
        {[1, 2, 3].map(i => (
          <div key={i} className="h-24 rounded-xl bg-[var(--color-bg-card)] animate-pulse" />
        ))}
      </div>
    )
  }

  if (error) {
    return (
      <div className="text-center py-16">
        <p className="text-[var(--color-danger)]">Failed to load sessions</p>
        <p className="text-sm text-[var(--color-text-muted)] mt-2">{String(error)}</p>
      </div>
    )
  }

  const sessions = data?.items ?? []

  return (
    <div>
      <h1 className="font-[var(--font-display)] text-xl md:text-2xl font-bold mb-4 md:mb-6">Sessions</h1>

      {sessions.length === 0 ? (
        <div className="text-center py-20 bg-[var(--color-bg-card)] rounded-2xl border border-[var(--color-border)]">
          <p className="text-4xl mb-4">◉</p>
          <p className="text-[var(--color-text-secondary)] font-medium">No sessions yet</p>
          <p className="text-sm text-[var(--color-text-muted)] mt-1">Start the DMS server and sit in front of the camera</p>
        </div>
      ) : (
        <div className="space-y-3">
          {sessions.map((session, i) => (
            <Link
              key={session.session_id}
              to={`/sessions/${session.session_id}`}
              className="card-reveal block bg-[var(--color-bg-card)] rounded-xl border border-[var(--color-border)] p-4 md:p-5 hover:border-[var(--color-info)] hover:bg-[var(--color-bg-hover)] transition-all group"
              style={{ animationDelay: `${i * 60}ms` }}
            >
              <div className="flex items-center justify-between">
                <div>
                  <p className="font-medium text-sm md:text-base truncate">{formatDate(session.started_at)}</p>
                  <p className="text-sm text-[var(--color-text-muted)] mt-0.5">
                    Duration: {formatDuration(session.total_duration_s)}
                    {session.status === 'active' && (
                      <span className="ml-2 inline-flex items-center gap-1 text-[var(--color-safe)]">
                        <span className="w-1.5 h-1.5 rounded-full bg-[var(--color-safe)] animate-pulse" />
                        Active
                      </span>
                    )}
                  </p>
                </div>
                <span className="text-[var(--color-text-muted)] group-hover:text-[var(--color-info)] transition-colors text-lg">→</span>
              </div>
            </Link>
          ))}
        </div>
      )}
    </div>
  )
}
