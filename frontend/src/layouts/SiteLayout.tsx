import { Outlet } from 'react-router-dom'

import { SiteFooter } from '../components/SiteFooter'
import { SiteHeader } from '../components/SiteHeader'

export function SiteLayout() {
  return (
    <div className="app-frame">
      <SiteHeader />
      <main className="site-main"><Outlet /></main>
      <SiteFooter />
    </div>
  )
}
