import { useEffect } from 'react'
import { Navigate, Outlet, Route, Routes } from 'react-router-dom'
import { hideSplash } from './lib/splash'
import { BottomNav, BottomNavSpacer } from './components/BottomNav'
import { NAV } from './lib/nav'
import { BookPage } from './pages/BookPage'
import { CatalogPage } from './pages/CatalogPage'
import { DocumentsPage } from './pages/DocumentsPage'
import { DonePage } from './pages/DonePage'
import { PackagePage } from './pages/PackagePage'
import { HelpPage } from './pages/HelpPage'
import { TripPage } from './pages/TripPage'
import { UiPreview } from './pages/UiPreview'

/** Mijoz ekranlari: pastki menyu bilan (Paketlar, Mening safarim, Yordam). */
function ClientLayout() {
  return (
    <>
      <Outlet />
      <BottomNavSpacer />
      <BottomNav items={NAV.client} />
    </>
  )
}

// Marshrutlar: docs/design/DESIGN.md, 6-bo'lim
export function App() {
  // Birinchi ekran chizilgach kirish ekranini yopamiz (index.html, #splash)
  useEffect(() => hideSplash(), [])

  return (
    <Routes>
      <Route element={<ClientLayout />}>
        <Route index element={<CatalogPage />} />
        <Route path="trip" element={<TripPage />} />
        <Route path="help" element={<HelpPage />} />
      </Route>
      {/* Paket va bron sahifalarida pastki menyu yo'q — o'rnida asosiy tugma */}
      <Route path="packages/:id" element={<PackagePage />} />
      <Route path="packages/:id/book" element={<BookPage />} />
      <Route path="bookings/:id/done" element={<DonePage />} />
      <Route path="trip/:id/documents" element={<DocumentsPage />} />
      {import.meta.env.DEV && <Route path="ui" element={<UiPreview />} />}
      <Route path="*" element={<Navigate to="/" replace />} />
    </Routes>
  )
}
