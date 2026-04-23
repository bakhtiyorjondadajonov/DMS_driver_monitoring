import { useState } from 'react'
import { useQuery, useMutation, useQueryClient } from '@tanstack/react-query'
import { apiFetch } from '../lib/api'
import type { Permit, User } from '../types/api'

function timeRemaining(expiresAt: number | null): string {
  if (!expiresAt) return 'Permanent'
  const remaining = expiresAt - Date.now() / 1000
  if (remaining <= 0) return 'Expired'
  const hours = Math.floor(remaining / 3600)
  const mins = Math.floor((remaining % 3600) / 60)
  if (hours > 24) return `${Math.floor(hours / 24)}d ${hours % 24}h`
  if (hours > 0) return `${hours}h ${mins}m`
  return `${mins}m`
}

export function PermitsPage() {
  const queryClient = useQueryClient()
  const [showGrant, setShowGrant] = useState(false)
  const [userId, setUserId] = useState('')
  const [duration, setDuration] = useState('24h')

  const { data: permits, isLoading } = useQuery({
    queryKey: ['permits'],
    queryFn: () => apiFetch<Permit[]>('/api/v1/permits'),
  })

  const { data: users } = useQuery({
    queryKey: ['users'],
    queryFn: () => apiFetch<User[]>('/api/v1/users'),
  })

  const grantMutation = useMutation({
    mutationFn: () =>
      apiFetch<Permit>('/api/v1/permits', {
        method: 'POST',
        body: JSON.stringify({ user_id: userId, duration_label: duration }),
      }),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ['permits'] })
      setShowGrant(false)
    },
  })

  const revokeMutation = useMutation({
    mutationFn: (permitId: string) =>
      apiFetch(`/api/v1/permits/${permitId}`, { method: 'DELETE' }),
    onSuccess: () => queryClient.invalidateQueries({ queryKey: ['permits'] }),
  })

  if (isLoading) {
    return (
      <div className="space-y-4">
        <h1 className="font-[var(--font-display)] text-xl md:text-2xl font-bold">Permits</h1>
        {[1, 2].map(i => <div key={i} className="h-24 rounded-xl bg-[var(--color-bg-card)] animate-pulse" />)}
      </div>
    )
  }

  return (
    <div>
      <div className="flex items-center justify-between mb-4 md:mb-6">
        <h1 className="font-[var(--font-display)] text-xl md:text-2xl font-bold">Permits</h1>
        <button
          onClick={() => setShowGrant(!showGrant)}
          className="px-3 md:px-4 py-2 text-xs md:text-sm font-medium bg-[var(--color-info)] text-white rounded-lg hover:brightness-110 transition-all"
        >
          {showGrant ? 'Cancel' : '+ Grant'}
        </button>
      </div>

      {showGrant && (
        <div className="card-reveal bg-[var(--color-bg-card)] rounded-2xl border border-[var(--color-info)] p-4 md:p-6 mb-4 md:mb-6">
          <h2 className="font-semibold mb-4">Grant New Permit</h2>
          <div className="space-y-4">
            <select
              value={userId}
              onChange={e => setUserId(e.target.value)}
              className="w-full px-4 py-2.5 bg-[var(--color-bg-primary)] border border-[var(--color-border)] rounded-xl text-sm"
            >
              <option value="">Select user...</option>
              {users?.map(u => (
                <option key={u.user_id} value={u.user_id}>{u.name} ({u.role})</option>
              ))}
            </select>
            <select
              value={duration}
              onChange={e => setDuration(e.target.value)}
              className="w-full px-4 py-2.5 bg-[var(--color-bg-primary)] border border-[var(--color-border)] rounded-xl text-sm"
            >
              <option value="1h">1 Hour</option>
              <option value="8h">8 Hours</option>
              <option value="24h">24 Hours</option>
              <option value="7d">7 Days</option>
              <option value="permanent">Permanent</option>
            </select>
            <button
              onClick={() => grantMutation.mutate()}
              disabled={!userId || grantMutation.isPending}
              className="w-full py-2.5 text-sm font-medium bg-[var(--color-safe)] text-white rounded-xl disabled:opacity-40 hover:brightness-110"
            >
              {grantMutation.isPending ? 'Granting...' : 'Grant Permit'}
            </button>
          </div>
        </div>
      )}

      {(!permits || permits.length === 0) ? (
        <div className="text-center py-20 bg-[var(--color-bg-card)] rounded-2xl border border-[var(--color-border)]">
          <p className="text-4xl mb-4">⬡</p>
          <p className="text-[var(--color-text-secondary)] font-medium">No permits</p>
        </div>
      ) : (
        <div className="space-y-3">
          {permits.map((permit, i) => {
            const expired = permit.expires_at !== null && permit.expires_at < Date.now() / 1000
            const active = !permit.revoked && !expired

            return (
              <div
                key={permit.permit_id}
                className={`card-reveal bg-[var(--color-bg-card)] rounded-xl border p-4 md:p-5 ${
                  active ? 'border-[var(--color-safe)]' : 'border-[var(--color-border)] opacity-60'
                }`}
                style={{ animationDelay: `${i * 60}ms` }}
              >
                <div className="flex items-center justify-between gap-3">
                  <div>
                    <p className="font-medium">User: {permit.user_id.slice(0, 8)}...</p>
                    <p className="text-sm text-[var(--color-text-muted)]">
                      {permit.duration_label} — {active ? timeRemaining(permit.expires_at) : permit.revoked ? 'Revoked' : 'Expired'}
                    </p>
                  </div>
                  {active && (
                    <button
                      onClick={() => revokeMutation.mutate(permit.permit_id)}
                      className="px-3 py-2 md:py-1.5 text-xs font-medium bg-[var(--color-danger-bg)] text-[var(--color-danger)] rounded-lg hover:brightness-125 flex-shrink-0"
                    >
                      Revoke
                    </button>
                  )}
                </div>
              </div>
            )
          })}
        </div>
      )}
    </div>
  )
}
