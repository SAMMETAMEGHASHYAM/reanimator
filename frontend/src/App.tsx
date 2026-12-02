import { useState, useEffect } from 'react'
import Dashboard from './pages/Dashboard'
import EditorPage from './pages/EditorPage'
import { healthz } from './api/client'
import { SAMPLES } from './api/samples'

type Page = 'dashboard' | 'editor'

export default function App() {
  const [page, setPage] = useState<Page>('dashboard')
  const [initialSource, setInitialSource] = useState('')
  const [online, setOnline] = useState<boolean | null>(null)

  useEffect(() => {
    let alive = true
    const ping = async () => {
      const ok = await healthz()
      if (alive) setOnline(ok)
    }
    ping()
    const id = setInterval(ping, 15_000)
    return () => { alive = false; clearInterval(id) }
  }, [])

  const openSample = (id: string) => {
    const s = SAMPLES.find(s => s.id === id)
    if (s) {
      setInitialSource(s.source)
      setPage('editor')
    }
  }

  const openEditor = () => setPage('editor')

  return (
    <div className="app">
      <header className="topbar">
        <button className="topbar-brand" onClick={() => setPage('dashboard')} style={{ background: 'none', border: 'none', cursor: 'pointer' }}>
          <span className="brand-icon">R</span>
          <span>REANIMATOR</span>
        </button>

        <nav className="topbar-nav">
          <button className={`nav-btn ${page === 'dashboard' ? 'active' : ''}`} onClick={() => setPage('dashboard')}>
            Dashboard
          </button>
          <button className={`nav-btn ${page === 'editor' ? 'active' : ''}`} onClick={openEditor}>
            Translator
          </button>
        </nav>

        <span
          className={`status-dot ${online === true ? 'online' : online === false ? 'offline' : ''}`}
          data-tip={online === true ? 'API online' : online === false ? 'API offline' : 'Checking…'}
        />
      </header>

      <main className="main-content">
        {page === 'dashboard' ? (
          <Dashboard onOpenSample={openSample} onOpenEditor={openEditor} />
        ) : (
          <EditorPage initialSource={initialSource} onSelectSample={openSample} />
        )}
      </main>
    </div>
  )
}
