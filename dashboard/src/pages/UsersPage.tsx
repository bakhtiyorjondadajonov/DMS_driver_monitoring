import { useState } from 'react'
import { useQuery, useMutation, useQueryClient } from '@tanstack/react-query'
import { apiFetch } from '../lib/api'
import { FaceEnrollment } from '../components/enrollment/FaceEnrollment'
import type { User, EnrollmentResult } from '../types/api'

type EnrollStep = 'idle' | 'info' | 'camera'

export function UsersPage() {
  const queryClient = useQueryClient()
  const [enrollStep, setEnrollStep] = useState<EnrollStep>('idle')
  const [name, setName] = useState('')
  const [role, setRole] = useState('owner')

  const { data: users, isLoading } = useQuery({
    queryKey: ['users'],
    queryFn: () => apiFetch<User[]>('/api/v1/users'),
    refetchInterval: 10_000,
  })

  const deleteMutation = useMutation({
    mutationFn: (userId: string) =>
      apiFetch(`/api/v1/users/${userId}`, { method: 'DELETE' }),
    onSuccess: () => queryClient.invalidateQueries({ queryKey: ['users'] }),
  })

  function handleStartEnroll() {
    setEnrollStep('info')
    setName('')
    setRole('owner')
  }

  function handleInfoNext() {
    if (!name.trim()) return
    setEnrollStep('camera')
  }

  function handleEnrollComplete(_result: EnrollmentResult) {
    queryClient.invalidateQueries({ queryKey: ['users'] })
    setEnrollStep('idle')
    setName('')
  }

  function handleCancel() {
    setEnrollStep('idle')
    setName('')
  }

  if (isLoading) {
    return (
      <div className="space-y-4">
        <h1 className="font-[var(--font-display)] text-xl md:text-2xl font-bold">Users</h1>
        {[1, 2].map(i => <div key={i} className="h-24 rounded-xl bg-[var(--color-bg-card)] animate-pulse" />)}
      </div>
    )
  }

  return (
    <div>
      <div className="flex items-center justify-between mb-4 md:mb-6">
        <h1 className="font-[var(--font-display)] text-xl md:text-2xl font-bold">Users</h1>
        {enrollStep === 'idle' && (
          <button
            onClick={handleStartEnroll}
            className="px-4 py-2 text-sm font-medium bg-[var(--color-info)] text-white rounded-lg hover:brightness-110 transition-all"
          >
            + Enroll User
          </button>
        )}
      </div>

      {/* Step 1: Enter name & role */}
      {enrollStep === 'info' && (
        <div className="card-reveal bg-[var(--color-bg-card)] rounded-2xl border border-[var(--color-info)] p-4 md:p-6 mb-4 md:mb-6">
          <h2 className="font-semibold mb-3 md:mb-4">New User Info</h2>
          <div className="space-y-4">
            <input
              type="text"
              value={name}
              onChange={e => setName(e.target.value)}
              placeholder="Name"
              autoFocus
              onKeyDown={e => e.key === 'Enter' && handleInfoNext()}
              className="w-full px-4 py-2.5 bg-[var(--color-bg-primary)] border border-[var(--color-border)] rounded-xl text-sm focus:outline-none focus:border-[var(--color-info)]"
            />
            <select
              value={role}
              onChange={e => setRole(e.target.value)}
              className="w-full px-4 py-2.5 bg-[var(--color-bg-primary)] border border-[var(--color-border)] rounded-xl text-sm focus:outline-none focus:border-[var(--color-info)]"
            >
              <option value="owner">Owner (Driver)</option>
              <option value="family">Family</option>
              <option value="friend">Friend</option>
              <option value="other">Other</option>
            </select>
            <div className="flex gap-3">
              <button
                onClick={handleCancel}
                className="flex-1 py-2.5 text-sm text-[var(--color-text-muted)] hover:text-[var(--color-text-primary)] transition-colors"
              >
                Cancel
              </button>
              <button
                onClick={handleInfoNext}
                disabled={!name.trim()}
                className="flex-1 py-2.5 text-sm font-medium bg-[var(--color-info)] text-white rounded-xl disabled:opacity-40 hover:brightness-110 transition-all"
              >
                Next — Open Camera
              </button>
            </div>
          </div>
        </div>
      )}

      {/* Step 2: Camera capture */}
      {enrollStep === 'camera' && (
        <div className="card-reveal bg-[var(--color-bg-card)] rounded-2xl border border-[var(--color-info)] p-4 md:p-6 mb-4 md:mb-6">
          <h2 className="font-semibold mb-1">Face Capture</h2>
          <p className="text-sm text-[var(--color-text-muted)] mb-4">
            Enrolling <span className="text-[var(--color-text-primary)] font-medium">{name}</span> as {role}
          </p>
          <FaceEnrollment
            name={name}
            role={role}
            onComplete={handleEnrollComplete}
            onCancel={handleCancel}
          />
        </div>
      )}

      {/* User list */}
      {(!users || users.length === 0) ? (
        <div className="text-center py-20 bg-[var(--color-bg-card)] rounded-2xl border border-[var(--color-border)]">
          <p className="text-4xl mb-4">&#9678;</p>
          <p className="text-[var(--color-text-secondary)] font-medium">No enrolled users</p>
          <p className="text-sm text-[var(--color-text-muted)] mt-2">
            Enroll your first face to activate the monitoring camera
          </p>
          {enrollStep === 'idle' && (
            <button
              onClick={handleStartEnroll}
              className="mt-4 px-6 py-2.5 text-sm font-medium bg-[var(--color-info)] text-white rounded-lg hover:brightness-110 transition-all"
            >
              + Enroll Your Face
            </button>
          )}
        </div>
      ) : (
        <div className="grid gap-3 sm:grid-cols-2">
          {users.map((user, i) => (
            <div
              key={user.user_id}
              className="card-reveal bg-[var(--color-bg-card)] rounded-xl border border-[var(--color-border)] p-4 md:p-5 flex items-center gap-3 md:gap-4"
              style={{ animationDelay: `${i * 60}ms` }}
            >
              {user.profile_photo_url ? (
                <img src={user.profile_photo_url} alt={user.name} className="w-12 h-12 rounded-full object-cover border border-[var(--color-border)]" />
              ) : (
                <div className="w-12 h-12 rounded-full bg-[var(--color-bg-hover)] flex items-center justify-center text-lg">
                  {user.name[0]?.toUpperCase()}
                </div>
              )}
              <div className="flex-1 min-w-0">
                <p className="font-medium truncate">{user.name}</p>
                <p className="text-xs text-[var(--color-text-muted)] capitalize">{user.role}</p>
              </div>
              <button
                onClick={() => {
                  if (confirm(`Delete ${user.name}?`)) {
                    deleteMutation.mutate(user.user_id)
                  }
                }}
                className="text-xs text-[var(--color-text-muted)] hover:text-[var(--color-danger)] transition-colors p-2 -mr-2 min-w-[44px] min-h-[44px] flex items-center justify-center"
              >
                &#10005;
              </button>
            </div>
          ))}
        </div>
      )}
    </div>
  )
}
