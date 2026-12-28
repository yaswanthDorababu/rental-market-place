import { Link } from 'react-router-dom'
import { ArrowUpRight, Package2 } from 'lucide-react'

const currentYear = new Date().getFullYear()

export function SiteFooter() {
  return (
    <footer className="site-footer">
      <div className="page-shell footer-main">
        <div className="footer-brand-block">
          <Link className="brand brand-light" to="/">
            <span className="brand-mark"><Package2 size={20} strokeWidth={2.4} /></span>
            <span>nearnest<span className="brand-period">.</span></span>
          </Link>
          <p>Make room for more. Find the things you need, closer to home.</p>
        </div>
        <div className="footer-links">
          <div>
            <span className="footer-heading">Explore</span>
            <a href="/#locality-first">Locality-first discovery</a>
            <a href="/#how-it-works">How it works</a>
          </div>
          <div>
            <span className="footer-heading">Your account</span>
            <Link to="/login">Sign in</Link>
            <Link to="/register">Create account</Link>
          </div>
          <div>
            <span className="footer-heading">The platform</span>
            <Link to="/api/docs/" target="_blank" rel="noreferrer">API documentation <ArrowUpRight size={13} /></Link>
            <span className="footer-coming">Catalog launch is in progress</span>
          </div>
        </div>
      </div>
      <div className="page-shell footer-bottom">
        <span>© {currentYear} Nearnest</span>
        <span>Built for local, trusted rentals.</span>
      </div>
    </footer>
  )
}
