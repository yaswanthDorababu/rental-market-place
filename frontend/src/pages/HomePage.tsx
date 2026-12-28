import { Link } from 'react-router-dom'
import {
  ArrowDownRight,
  ArrowRight,
  ArrowUpRight,
  CalendarDays,
  Check,
  Compass,
  HeartHandshake,
  MapPin,
  PackageOpen,
  ShieldCheck,
  Sparkles,
} from 'lucide-react'

import { useAuthStore } from '../stores/authStore'
import { Button } from '../components/ui/Button'
import { Card } from '../components/ui/Card'

const principles = [
  {
    icon: MapPin,
    number: '01',
    title: 'Start close by',
    detail: 'A nearby-first mindset makes borrowing simpler and communities stronger.',
  },
  {
    icon: ShieldCheck,
    number: '02',
    title: 'Know who you’re renting from',
    detail: 'People and businesses have their own clearly scoped workspaces.',
  },
  {
    icon: HeartHandshake,
    number: '03',
    title: 'Make sharing work',
    detail: 'Rent the useful things you need. Give your own things more life between uses.',
  },
]

export function HomePage() {
  const signedIn = useAuthStore((state) => Boolean(state.tokens))

  return (
    <>
      <section className="hero-section">
        <div className="page-shell hero-grid">
          <div className="hero-copy">
            <div className="eyebrow"><span className="eyebrow-dot" /> A more local way to rent</div>
            <h1>Good things are <span>closer than</span> you think.</h1>
            <p className="hero-lede">
              Make room for more with a rental marketplace designed around the people and places
              nearby.
            </p>
            <div className="hero-actions">
              <Button size="lg" asChild>
                <Link to={signedIn ? '/app/workspaces' : '/register'}>
                  {signedIn ? 'Go to your workspace' : 'Get started'} <ArrowRight size={17} />
                </Link>
              </Button>
              <a className="text-link" href="#how-it-works">
                See how it works <ArrowDownRight size={16} />
              </a>
            </div>
            <div className="hero-note">
              <span className="avatar-stack" aria-hidden="true">
                <i>R</i><i>M</i><i>J</i>
              </span>
              <span>Built to make local sharing feel natural.</span>
            </div>
          </div>

          <div className="hero-art" aria-label="Illustration of a connected local rental community">
            <div className="art-orbit orbit-one" />
            <div className="art-orbit orbit-two" />
            <div className="art-sun" />
            <div className="art-label art-label-top"><Sparkles size={15} /> Made for nearby</div>
            <div className="art-tile tile-center">
              <div className="tile-symbol"><PackageOpen size={35} strokeWidth={1.7} /></div>
              <span className="tile-kicker">SHARE MORE</span>
              <strong>Keep good<br />things in use.</strong>
              <span className="tile-arrow"><ArrowUpRight size={18} /></span>
            </div>
            <div className="art-tile tile-left">
              <span className="tile-avatar avatar-olive">N</span>
              <span><b>Neighbourhood</b><small>starts with trust</small></span>
              <Check size={16} className="tile-check" />
            </div>
            <div className="art-tile tile-right">
              <MapPin size={17} />
              <span><b>Near you</b><small>discovery, soon</small></span>
            </div>
            <div className="art-label art-label-bottom"><span /> PEOPLE · PLACES · PURPOSE</div>
          </div>
        </div>
        <div className="page-shell hero-bottom">
          <span>Rent locally. Live a little lighter.</span>
          <a href="#locality-first">Why locality-first <ArrowDownRight size={14} /></a>
        </div>
      </section>

      <section className="discovery-section" id="locality-first">
        <div className="page-shell">
          <div className="section-heading discovery-heading">
            <div>
              <span className="section-kicker">A marketplace, taking shape</span>
              <h2>Your next find starts <em>around here.</em></h2>
              <p>We’re building the catalog and locality-first discovery experience now.</p>
            </div>
            <div className="availability-badge"><span /> Catalog arriving in the next build phase</div>
          </div>

          <Card className="discovery-placeholder">
            <div className="discover-icon"><Compass size={26} /></div>
            <div className="discover-content">
              <h3>Nearby rentals will show up here</h3>
              <p>Search and category browsing will connect when the catalog and discovery APIs are ready. No sample listings, just real local inventory.</p>
            </div>
            <div className="discover-aside"><MapPin size={15} /> Location search <span>Not available yet</span></div>
          </Card>
        </div>
      </section>

      <section className="principles-section" id="how-it-works">
        <div className="page-shell">
          <div className="section-heading principles-heading">
            <span className="section-kicker">A better kind of marketplace</span>
            <h2>Made for the way <em>neighbours share.</em></h2>
            <p>Clear accounts and workspaces are here first. Local discovery follows with real inventory.</p>
          </div>
          <div className="principle-grid">
            {principles.map(({ icon: Icon, number, title, detail }) => (
              <Card className="principle-card" key={number}>
                <div className="principle-card-top"><span>{number}</span><Icon size={20} /></div>
                <h3>{title}</h3>
                <p>{detail}</p>
              </Card>
            ))}
          </div>
        </div>
      </section>

      <section className="provider-cta">
        <div className="page-shell">
          <div className="provider-banner">
            <div className="provider-decoration" aria-hidden="true"><CalendarDays /><span /><span /></div>
            <div>
              <span className="section-kicker">For people with useful things</span>
              <h2>Make your things part of <em>something good.</em></h2>
              <p>Create an individual or business workspace today. Listing tools will arrive with the catalog.</p>
            </div>
            <Button variant="accent" size="lg" asChild>
              <Link to={signedIn ? '/app/workspaces' : '/register'}>
                {signedIn ? 'Open your workspace' : 'Become a provider'} <ArrowRight size={17} />
              </Link>
            </Button>
          </div>
        </div>
      </section>
    </>
  )
}
