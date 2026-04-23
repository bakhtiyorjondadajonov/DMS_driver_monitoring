import { Link } from 'react-router'

interface OnboardingBannerProps {
  paired: boolean
  hasUsers: boolean
}

export function OnboardingBanner({ paired, hasUsers }: OnboardingBannerProps) {
  if (paired && hasUsers) return null

  return (
    <div className="mb-4 md:mb-6 bg-[var(--color-info-bg)] border border-[var(--color-info)] rounded-xl p-3 md:p-4">
      <p className="text-sm font-medium text-[var(--color-info)] mb-3">
        Complete setup to start monitoring
      </p>
      <div className="space-y-2">
        <div className="flex items-center gap-2 text-sm">
          <span className={paired
            ? 'text-[var(--color-safe)]'
            : 'text-[var(--color-text-muted)]'
          }>
            {paired ? '\u2713' : '1.'}
          </span>
          <span className={paired
            ? 'text-[var(--color-text-muted)] line-through'
            : 'text-[var(--color-text-primary)]'
          }>
            Pair device with setup code
          </span>
        </div>
        <div className="flex items-center gap-2 text-sm">
          <span className={hasUsers
            ? 'text-[var(--color-safe)]'
            : 'text-[var(--color-text-muted)]'
          }>
            {hasUsers ? '\u2713' : '2.'}
          </span>
          {hasUsers ? (
            <span className="text-[var(--color-text-muted)] line-through">
              Enroll your face
            </span>
          ) : (
            <Link
              to="/users"
              className="text-[var(--color-info)] hover:underline"
            >
              Enroll your face
            </Link>
          )}
        </div>
      </div>
      {paired && !hasUsers && (
        <p className="text-xs text-[var(--color-text-muted)] mt-3">
          The camera will start automatically after enrollment
        </p>
      )}
    </div>
  )
}
