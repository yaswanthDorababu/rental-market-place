import { useState } from 'react'
import { Link, NavLink, Outlet, useNavigate } from 'react-router-dom'
import {
  ArrowLeft,
  Boxes,
  ChevronDown,
  CircleUserRound,
  Menu,
  Package2,
  Settings2,
  Store,
  X,
} from 'lucide-react'

import { authApi } from '../api/auth'
import { useAuthStore } from '../stores/authStore'
import { Button } from '../components/ui/Button'
import { ThemeToggle } from '../components/ThemeToggle'

const workspaceLinks = [
  { to: '/app/workspaces', label: 'Workspaces', icon: Store, end: true },
  { to: '/app/profile', label: 'Account profile', icon: CircleUserRound },
]

export function AppLayout() {
  const [mobileOpen, setMobileOpen] = useState(false)
  const account = useAuthStore((state) => state.account)
  const clear = useAuthStore((state) => state.clear)
  const navigate = useNavigate()

  async function logout() {
    const refresh = useAuthStore.getState().tokens?.refresh
    let revocationFailed = false
    try {
      if (refresh) await authApi.logout(refresh)
    } catch {
      revocationFailed = true
    } finally {
      clear()
      navigate(revocationFailed ? '/login' : '/', {
        replace: true,
        state: revocationFailed
          ? { notice: 'Signed out on this device, but the server could not confirm token revocation.' }
          : undefined,
      })
    }
  }

  const navigation = (
    <>
      <div className="sidebar-label">YOUR ACCOUNT</div>
      {workspaceLinks.map(({ to, label, icon: Icon, end }) => (
        <NavLink
          key={to}
          to={to}
          end={end}
          className={({ isActive }) => `sidebar-link${isActive ? ' sidebar-link-active' : ''}`}
          onClick={() => setMobileOpen(false)}
        >
          <Icon size={17} /> <span>{label}</span>
        </NavLink>
      ))}
      <div className="sidebar-label sidebar-label-spaced">COMING WITH THE CATALOG</div>
      <div className="sidebar-link sidebar-link-disabled" aria-disabled="true"><Boxes size={17} /><span>Listings & inventory</span><small>Later</small></div>
      <div className="sidebar-link sidebar-link-disabled" aria-disabled="true"><Settings2 size={17} /><span>Bookings & operations</span><small>Later</small></div>
      <div className="sidebar-bottom">
        <div className="sidebar-account">
          <span className="account-avatar">{(account?.first_name || account?.email || 'A').slice(0, 1).toUpperCase()}</span>
          <span className="sidebar-account-copy"><b>{account?.first_name || 'Your account'}</b><small>{account?.email}</small></span>
          <ChevronDown size={15} />
        </div>
        <Button className="w-full" variant="secondary" onClick={logout}>Sign out</Button>
      </div>
    </>
  )

  return (
    <div className="app-shell">
      <aside className="app-sidebar">
        <Link className="brand app-brand" to="/">
          <span className="brand-mark"><Package2 size={20} /></span><span>nearnest<span className="brand-period">.</span></span>
        </Link>
        <div className="sidebar-nav">{navigation}</div>
        <Link className="back-marketplace" to="/"><ArrowLeft size={14} /> Back to marketplace</Link>
      </aside>
      {mobileOpen && (
        <div className="mobile-sidebar-overlay" onClick={() => setMobileOpen(false)}>
          <aside className="mobile-sidebar" onClick={(event) => event.stopPropagation()}>
            <div className="mobile-sidebar-top">
              <Link className="brand app-brand" to="/"><span className="brand-mark"><Package2 size={20} /></span><span>nearnest<span className="brand-period">.</span></span></Link>
              <button className="mobile-menu-button" aria-label="Close navigation" onClick={() => setMobileOpen(false)}><X size={21} /></button>
            </div>
            <div className="sidebar-nav">{navigation}</div>
          </aside>
        </div>
      )}
      <div className="app-main-column">
        <header className="app-topbar">
          <button className="mobile-menu-button app-mobile-trigger" aria-label="Open navigation" onClick={() => setMobileOpen(true)}><Menu size={21} /></button>
          <div className="app-topbar-context"><span>ACCOUNT</span><b>Workspace access</b></div>
          <ThemeToggle />
          <div className="topbar-user"><span className="account-avatar">{(account?.first_name || account?.email || 'A').slice(0, 1).toUpperCase()}</span><span>{account?.first_name || account?.email}</span></div>
        </header>
        <main className="app-content"><Outlet /></main>
      </div>
    </div>
  )
}
