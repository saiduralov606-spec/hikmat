import { StrictMode } from 'react'
import { createRoot } from 'react-dom/client'
import { BrowserRouter } from 'react-router-dom'
import { App } from './App'
import './index.css'
import { initTelegram } from './lib/telegram'
import { initScript } from './lib/translit'

initTelegram()
// Avval kirill tanlangan bo'lsa — React chizgan matnlar ham darhol o'giriladi
initScript()

createRoot(document.getElementById('root')!).render(
  <StrictMode>
    <BrowserRouter>
      <App />
    </BrowserRouter>
  </StrictMode>,
)
