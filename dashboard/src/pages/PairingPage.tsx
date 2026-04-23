import { useState } from 'react'
import { useNavigate } from 'react-router'
import { useAuth } from '../context/AuthContext'
import { apiFetch } from '../lib/api'
import type { PairResponse } from '../types/api'

export function PairingPage() {
  const [code, setCode] = useState('')
  const [error, setError] = useState('')
  const [loading, setLoading] = useState(false)
  const { login } = useAuth()
  const navigate = useNavigate()

  async function handlePair(e: React.FormEvent) {
    e.preventDefault()
    setError('')
    setLoading(true)

    try {
      const result = await apiFetch<PairResponse>('/api/v1/setup/pair', {
        method: 'POST',
        body: JSON.stringify({ code: code.toUpperCase(), label: 'Dashboard' }),
      })
      login(result.token)
      navigate('/users')
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Failed to pair')
    } finally {
      setLoading(false)
    }
  }

  return (
    <div className="min-h-screen flex items-center justify-center bg-[var(--color-bg-primary)] p-3 sm:p-4">
      <div className="w-full max-w-md">
        <div className="text-center mb-6 md:mb-8">
          <h1 className="font-[var(--font-display)] text-2xl md:text-3xl font-bold tracking-tight mb-2">
            DMS
          </h1>
          <p className="text-[var(--color-text-secondary)] text-sm">
            Driver Monitoring System
          </p>
        </div>

        <div className="bg-[var(--color-bg-card)] rounded-2xl border border-[var(--color-border)] p-5 sm:p-8 shadow-2xl">
          <h2 className="text-lg font-semibold mb-1">Device Pairing</h2>
          <p className="text-sm text-[var(--color-text-muted)] mb-6">
            Enter the setup code shown on the server console
          </p>

          <form onSubmit={handlePair} className="space-y-4">
            <input
              type="text"
              value={code}
              onChange={(e) => setCode(e.target.value.toUpperCase())}
              placeholder="ENTER CODE"
              maxLength={8}
              className="w-full px-4 py-3 bg-[var(--color-bg-primary)] border border-[var(--color-border)] rounded-xl text-center font-[var(--font-display)] text-lg sm:text-xl tracking-[0.15em] sm:tracking-[0.3em] placeholder:text-[var(--color-text-muted)] placeholder:tracking-[0.1em] sm:placeholder:tracking-[0.15em] placeholder:text-sm sm:placeholder:text-base focus:outline-none focus:border-[var(--color-info)] focus:ring-1 focus:ring-[var(--color-info)] transition-colors"
            />

            {error && (
              <p className="text-sm text-[var(--color-danger)] text-center">{error}</p>
            )}

            <button
              type="submit"
              disabled={code.length < 4 || loading}
              className="w-full py-3 rounded-xl font-medium text-sm bg-[var(--color-info)] text-white hover:brightness-110 disabled:opacity-40 disabled:cursor-not-allowed transition-all"
            >
              {loading ? 'Pairing...' : 'Pair Device'}
            </button>
          </form>
        </div>

        <p className="text-center text-xs text-[var(--color-text-muted)] mt-6">
          The setup code is printed in the server terminal when you start DMS
        </p>
      </div>
    </div>
  )
}
