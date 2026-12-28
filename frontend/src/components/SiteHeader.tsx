import { useState } from 'react'
import { Link, useNavigate } from 'react-router-dom'
import { ArrowRight, Compass, Menu, Package2, UserRound, X } from 'lucide-react'

import { authApi } from '../api/auth'
import { useAuthStore } from '../stores/authStore'
import { ThemeToggle } from './ThemeToggle'
import { Button } from './ui/Button'

export function SiteHeader() {
  const [menuOpen, setMenuOpen] = useState(false)
  const navigate = useNavigate()
  const account = useAuthStore((state) => state.account)
  const tokens = useAuthStore((state) => state.tokens)
  const clear = useAuthStore((state) => state.clear)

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

  const navLinks = (
    <>
      <a href="/#how-it-works" onClick={() => setMenuOpen(false)}>How it works</a>
      <a href="/#locality-first" onClick={() => setMenuOpen(false)}>Discover locally</a>
    </>
  )

  return (
    <header className="site-header">
      <div className="page-shell header-inner">
        <Link className="brand" to="/" aria-label="Nearnest home">
          <span className="brand-mark"><Package2 size={21} strokeWidth={2.4} /></span>
          <span>nearnest<span className="brand-period">.</span></span>
        </Link>

        <nav className="desktop-nav" aria-label="Main navigation">{navLinks}</nav>

        <div className="header-actions">
          <button className="location-pill" type="button" disabled aria-label="Local discovery coming soon">
            <Compass size={16} />
            <span>Local discovery</span>
            <span className="soon-tag">Soon</span>
          </button>
          <ThemeToggle />
          {tokens ? (
            <>
              <Button variant="quiet" size="sm" asChild>
                <Link to="/app/workspaces">{account?.first_name || 'Your account'} <ArrowRight size={15} /></Link>
              </Button>
              <Button variant="secondary" size="sm" onClick={logout}>Sign out</Button>
            </>
          ) : (
            <>
              <Button variant="quiet" size="sm" asChild>
                <Link to="/login"><UserRound size={15} /> Sign in</Link>
              </Button>
              <Button size="sm" asChild><Link to="/register">Create account</Link></Button>
            </>
          )}
        </div>

        <button
          aria-label={menuOpen ? 'Close menu' : 'Open menu'}
          aria-expanded={menuOpen}
          className="mobile-menu-button"
          onClick={() => setMenuOpen((open) => !open)}
          type="button"
        >
          {menuOpen ? <X size={22} /> : <Menu size={22} />}
        </button>
      </div>
      {menuOpen && (
        <div className="mobile-menu">
          <nav aria-label="Mobile navigation">{navLinks}</nav>
          <ThemeToggle />
          {tokens ? (
            <Link to="/app/workspaces" onClick={() => setMenuOpen(false)}>Your workspaces</Link>
          ) : (
            <div className="mobile-menu-actions">
              <Button variant="secondary" asChild><Link to="/login" onClick={() => setMenuOpen(false)}>Sign in</Link></Button>
              <Button asChild><Link to="/register" onClick={() => setMenuOpen(false)}>Create account</Link></Button>
            </div>
          )}
        </div>
      )}
    </header>
  )
}
