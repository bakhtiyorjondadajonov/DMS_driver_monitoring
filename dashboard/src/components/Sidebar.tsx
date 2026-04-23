import { useState } from 'react'
import { NavLink, useLocation } from 'react-router'
import { useAuth } from '../context/AuthContext'

const NAV_ITEMS = [
  { to: '/', label: 'Sessions', icon: '◉' },
  { to: '/alerts', label: 'Alerts', icon: '⚠' },
  { to: '/users', label: 'Users', icon: '◎' },
  { to: '/permits', label: 'Permits', icon: '⬡' },
  { to: '/settings', label: 'Settings', icon: '⚙' },
]

export function Sidebar() {
  const [open, setOpen] = useState(false)
  const { logout } = useAuth()
  const location = useLocation()

  return (
    <>
      {/* Mobile hamburger */}
      <button
        className="fixed top-4 left-4 z-50 lg:hidden rounded-lg p-2 text-[var(--color-text-secondary)] hover:text-[var(--color-text-primary)] hover:bg-[var(--color-bg-hover)] transition-colors"
        onClick={() => setOpen(!open)}
      >
        <svg width="24" height="24" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2">
          {open ? (
            <path d="M6 6l12 12M6 18L18 6" />
          ) : (
            <path d="M3 6h18M3 12h18M3 18h18" />
          )}
        </svg>
      </button>

      {/* Overlay */}
      {open && (
        <div
          className="fixed inset-0 z-30 bg-black/60 backdrop-blur-sm lg:hidden"
          onClick={() => setOpen(false)}
        />
      )}

      {/* Sidebar */}
      <aside
        className={`
          fixed inset-y-0 left-0 z-40 w-64 flex flex-col
          bg-[var(--color-sidebar)] border-r border-[var(--color-border)]
          transform transition-transform duration-200 ease-out
          ${open ? 'translate-x-0' : '-translate-x-full'}
          lg:relative lg:translate-x-0
        `}
      >
        {/* Logo */}
        <div className="p-4 md:p-6 border-b border-[var(--color-border)]">
          <h1 className="font-[var(--font-display)] text-lg font-bold tracking-tight text-[var(--color-text-primary)]">
            DMS
          </h1>
          <p className="text-xs text-[var(--color-text-muted)] mt-0.5 tracking-wider uppercase">
            Driver Monitor
          </p>
        </div>

        {/* Navigation */}
        <nav className="flex-1 px-3 py-4 space-y-1">
          {NAV_ITEMS.map(({ to, label, icon }) => {
            const isActive = location.pathname === to ||
              (to !== '/' && location.pathname.startsWith(to))

            return (
              <NavLink
                key={to}
                to={to}
                onClick={() => setOpen(false)}
                className={`
                  flex items-center gap-3 px-3 py-2.5 rounded-lg text-sm font-medium
                  transition-all duration-150
                  ${isActive
                    ? 'bg-[var(--color-sidebar-active)] text-[var(--color-text-primary)] shadow-sm'
                    : 'text-[var(--color-text-secondary)] hover:bg-[var(--color-sidebar-hover)] hover:text-[var(--color-text-primary)]'
                  }
                `}
              >
                <span className="text-base w-5 text-center">{icon}</span>
                {label}
              </NavLink>
            )
          })}
        </nav>

        {/* Footer */}
        <div className="p-3 border-t border-[var(--color-border)]">
          <button
            onClick={logout}
            className="w-full px-3 py-2 text-xs text-[var(--color-text-muted)] hover:text-[var(--color-danger)] rounded-lg hover:bg-[var(--color-danger-bg)] transition-colors text-left"
          >
            Disconnect
          </button>
        </div>
      </aside>
    </>
  )
}
