import type { ReactNode } from 'react'
import { Link } from 'react-router-dom'
import { ArrowLeft, Package2, ShieldCheck } from 'lucide-react'

export function AuthFrame({
  title,
  description,
  children,
}: {
  title: string
  description: string
  children: ReactNode
}) {
  return (
    <section className="auth-section">
      <div className="auth-aside">
        <Link className="brand brand-light auth-brand" to="/">
          <span className="brand-mark"><Package2 size={20} /></span><span>nearnest<span className="brand-period">.</span></span>
        </Link>
        <div className="auth-aside-copy">
          <span className="section-kicker">A local marketplace</span>
          <h2>Useful things.<br /><em>Closer together.</em></h2>
          <p>One account for your personal and provider workspaces. Your access stays scoped to the workspaces you belong to.</p>
        </div>
        <div className="auth-assurance"><ShieldCheck size={17} /> Your account, your workspaces, your control.</div>
      </div>
      <div className="auth-main">
        <div className="auth-card-wrap">
          <Link to="/" className="back-home"><ArrowLeft size={15} /> Back to home</Link>
          <div className="auth-card">
            <span className="section-kicker">Welcome to Nearnest</span>
            <h1>{title}</h1>
            <p className="auth-description">{description}</p>
            {children}
          </div>
        </div>
      </div>
    </section>
  )
}
