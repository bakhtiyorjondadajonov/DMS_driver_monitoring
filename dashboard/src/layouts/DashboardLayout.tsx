import { Outlet } from 'react-router'
import { useQuery } from '@tanstack/react-query'
import { Sidebar } from '../components/Sidebar'
import { OnboardingBanner } from '../components/OnboardingBanner'
import { apiFetch } from '../lib/api'
import type { SetupStatus } from '../types/api'

export function DashboardLayout() {
  const { data: setup } = useQuery({
    queryKey: ['setup-status'],
    queryFn: () => apiFetch<SetupStatus>('/api/v1/setup/status'),
    refetchInterval: 5000,
  })

  return (
    <div className="flex h-screen overflow-hidden">
      <Sidebar />
      <main className="flex-1 overflow-y-auto pt-14 lg:pt-0 p-4 sm:p-6 lg:p-8">
        <div className="page-enter max-w-6xl mx-auto w-full">
          {setup && !setup.onboarding_complete && (
            <OnboardingBanner
              paired={!setup.pairing_required}
              hasUsers={setup.has_enrolled_users}
            />
          )}
          <Outlet />
        </div>
      </main>
    </div>
  )
}
