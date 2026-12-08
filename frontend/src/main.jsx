import { StrictMode } from 'react'
import { createRoot } from 'react-dom/client'
import './index.css'
import App from './App.jsx'
import { AuthGate } from './components/AuthGate'
import { initTheme } from './utils/theme'
import { applySettings, getSettings } from './utils/settings'
import { clearChat } from './utils/watchlist'

initTheme()
applySettings()
if (!getSettings().chatSave) clearChat()   // 대화 저장을 껐다면 지난 대화는 지움

createRoot(document.getElementById('root')).render(
  <StrictMode>
    <AuthGate>
      <App />
    </AuthGate>
  </StrictMode>,
)
