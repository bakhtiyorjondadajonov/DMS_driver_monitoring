import { useQuery } from '@tanstack/react-query'
import { apiFetch } from '../lib/api'
import type { SystemStatus, VersionInfo } from '../types/api'

export function SettingsPage() {
  const { data: status } = useQuery({
    queryKey: ['status'],
    queryFn: () => apiFetch<SystemStatus>('/api/v1/status'),
    refetchInterval: 10000,
  })

  const { data: version } = useQuery({
    queryKey: ['version'],
    queryFn: () => apiFetch<VersionInfo>('/api/v1/version'),
  })

  return (
    <div>
      <h1 className="font-[var(--font-display)] text-xl md:text-2xl font-bold mb-4 md:mb-6">Settings</h1>

      <div className="grid gap-3 md:gap-4 sm:grid-cols-2">
        <div className="card-reveal bg-[var(--color-bg-card)] rounded-2xl border border-[var(--color-border)] p-4 md:p-6">
          <h2 className="font-[var(--font-display)] text-sm font-semibold uppercase tracking-wider text-[var(--color-text-muted)] mb-4">
            System Status
          </h2>
          <div className="space-y-3">
            <div className="flex justify-between">
              <span className="text-sm text-[var(--color-text-secondary)]">Status</span>
              <span className={`text-sm font-medium ${status?.status === 'running' ? 'text-[var(--color-safe)]' : 'text-[var(--color-danger)]'}`}>
                {status?.status ?? '—'}
              </span>
            </div>
            <div className="flex justify-between">
              <span className="text-sm text-[var(--color-text-secondary)]">Platform</span>
              <span className="text-sm font-medium">{status?.platform ?? '—'}</span>
            </div>
            <div className="flex justify-between">
              <span className="text-sm text-[var(--color-text-secondary)]">Uptime</span>
              <span className="text-sm font-medium font-[var(--font-display)]">
                {status ? `${Math.floor(status.uptime_s / 60)}m ${Math.floor(status.uptime_s % 60)}s` : '—'}
              </span>
            </div>
          </div>
        </div>

        <div className="card-reveal bg-[var(--color-bg-card)] rounded-2xl border border-[var(--color-border)] p-4 md:p-6" style={{ animationDelay: '60ms' }}>
          <h2 className="font-[var(--font-display)] text-sm font-semibold uppercase tracking-wider text-[var(--color-text-muted)] mb-4">
            Version
          </h2>
          <div className="space-y-3">
            <div className="flex justify-between">
              <span className="text-sm text-[var(--color-text-secondary)]">DMS</span>
              <span className="text-sm font-medium font-[var(--font-display)]">{version?.version ?? '—'}</span>
            </div>
            <div className="flex justify-between">
              <span className="text-sm text-[var(--color-text-secondary)]">Python</span>
              <span className="text-sm font-medium font-[var(--font-display)]">{version?.python ?? '—'}</span>
            </div>
            <div className="flex justify-between">
              <span className="text-sm text-[var(--color-text-secondary)]">FastAPI</span>
              <span className="text-sm font-medium font-[var(--font-display)]">{version?.fastapi ?? '—'}</span>
            </div>
          </div>
        </div>
      </div>

      <div className="mt-6 md:mt-8 bg-[var(--color-bg-card)] rounded-2xl border border-[var(--color-border)] p-4 md:p-6">
        <h2 className="font-[var(--font-display)] text-sm font-semibold uppercase tracking-wider text-[var(--color-text-muted)] mb-4">
          About
        </h2>
        <p className="text-sm text-[var(--color-text-secondary)]">
          AI Driver Monitoring System — open-source edge-AI for driver safety monitoring and authorization.
        </p>
        <p className="text-xs text-[var(--color-text-muted)] mt-2">MIT License</p>
      </div>
    </div>
  )
}
