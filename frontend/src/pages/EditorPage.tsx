import { useState, useEffect, useRef } from 'react'
import { translate, check, CheckResponse } from '../api/client'
import { SAMPLES } from '../api/samples'
import ResultPanel from '../components/ResultPanel'

type Mode = 'translate' | 'check'

interface Props {
  initialSource: string
  onSelectSample: (id: string) => void
}

export default function EditorPage({ initialSource, onSelectSample }: Props) {
  const [source, setSource] = useState(initialSource)
  const [mode, setMode] = useState<Mode>('translate')
  const [python, setPython] = useState('')
  const [checkResult, setCheckResult] = useState<CheckResponse | null>(null)
  const [error, setError] = useState('')
  const [loading, setLoading] = useState(false)
  const [maxExamples, setMaxExamples] = useState(50)
  const [copied, setCopied] = useState(false)
  const textareaRef = useRef<HTMLTextAreaElement>(null)

  // Load new source when changed externally (from Dashboard)
  useEffect(() => {
    if (initialSource) {
      setSource(initialSource)
      setPython('')
      setCheckResult(null)
      setError('')
    }
  }, [initialSource])

  const reset = () => {
    setSource('')
    setPython('')
    setCheckResult(null)
    setError('')
    textareaRef.current?.focus()
  }

  const handleSampleChange = (e: React.ChangeEvent<HTMLSelectElement>) => {
    const id = e.target.value
    if (id) onSelectSample(id)
  }

  const runTranslate = async () => {
    if (!source.trim()) { setError('Please enter COBOL source first.'); return }
    setLoading(true); setError(''); setPython(''); setCheckResult(null)
    try {
      const res = await translate(source)
      setPython(res.python)
      setMode('translate')
    } catch (e) {
      setError(e instanceof Error ? e.message : String(e))
    } finally {
      setLoading(false)
    }
  }

  const runCheck = async () => {
    if (!source.trim()) { setError('Please enter COBOL source first.'); return }
    setLoading(true); setError(''); setCheckResult(null)
    try {
      const res = await check(source, maxExamples)
      setCheckResult(res)
      setMode('check')
    } catch (e) {
      setError(e instanceof Error ? e.message : String(e))
    } finally {
      setLoading(false)
    }
  }

  const copyPython = async () => {
    if (!python) return
    await navigator.clipboard.writeText(python)
    setCopied(true)
    setTimeout(() => setCopied(false), 1800)
  }

  // Estimate verification time based on examples
  const getEstimatedTime = () => {
    if (maxExamples <= 50) return '5-10 seconds'
    if (maxExamples <= 100) return '10-20 seconds'
    if (maxExamples <= 200) return '20-40 seconds'
    return '1-2 minutes'
  }

  return (
    <div className="editor-page">
      {/* Toolbar */}
      <div className="editor-toolbar">
        <span className="toolbar-title">SAMPLE:</span>
        <select className="sample-select" onChange={handleSampleChange} value="">
          <option value="">Load sample…</option>
          {SAMPLES.map(s => (
            <option key={s.id} value={s.id}>{s.name}</option>
          ))}
        </select>

        <div style={{ flex: 1 }} />

        <button className="btn btn-ghost btn-sm" onClick={reset} disabled={loading}>
          Clear
        </button>

        <button className="btn btn-ghost btn-sm" onClick={runTranslate} disabled={loading || !source.trim()}>
          {loading && mode === 'translate' ? <><span className="spinner" /> Translating…</> : '⚡ Translate'}
        </button>

        <div style={{ display: 'flex', alignItems: 'center', gap: 8, background: 'var(--bg-700)', borderRadius: 'var(--radius-sm)', padding: '4px 10px', border: '1px solid var(--border)' }}>
          <span style={{ fontSize: '0.78rem', color: 'var(--text-muted)', whiteSpace: 'nowrap' }}>examples:</span>
          <input
            type="range" min={5} max={500} step={5}
            value={maxExamples}
            onChange={e => setMaxExamples(Number(e.target.value))}
            style={{ width: 80 }}
            disabled={loading}
          />
          <span style={{ fontSize: '0.78rem', fontFamily: 'var(--font-mono)', color: 'var(--accent)', minWidth: 32 }}>{maxExamples}</span>
        </div>

        <button className="btn btn-primary btn-sm" onClick={runCheck} disabled={loading || !source.trim()}>
          {loading && mode === 'check' ? <><span className="spinner" /> Verifying…</> : '🧪 Verify'}
        </button>
      </div>

      {/* Left pane — COBOL source */}
      <div className="pane">
        <div className="pane-header">
          <span className="pane-label">COBOL SOURCE</span>
          <span style={{ color: 'var(--text-muted)', fontSize: '0.75rem' }}>
            {source.trim().split('\n').length} lines
          </span>
        </div>
        <div className="pane-body">
          <textarea
            ref={textareaRef}
            className="cobol-editor"
            value={source}
            onChange={e => setSource(e.target.value)}
            placeholder={`IDENTIFICATION DIVISION.\nPROGRAM-ID. HELLO.\nDATA DIVISION.\nWORKING-STORAGE SECTION.\n01 X PIC 9(3).\nPROCEDURE DIVISION.\nMAIN-PARA.\n    MOVE 42 TO X.\n    DISPLAY X.\n    STOP RUN.`}
            spellCheck={false}
            autoComplete="off"
            autoCorrect="off"
            autoCapitalize="off"
          />
        </div>
      </div>

      {/* Right pane — output */}
      <div className="pane">
        <div className="pane-header">
          <div className="tabs">
            <button className={`tab-btn ${mode === 'translate' ? 'active' : ''}`} onClick={() => setMode('translate')}>
              Python
            </button>
            <button className={`tab-btn ${mode === 'check' ? 'active' : ''}`} onClick={() => setMode('check')}>
              Verification
            </button>
          </div>
          {python && mode === 'translate' && (
            <button className="btn btn-ghost btn-sm" onClick={copyPython}>
              {copied ? '✓ Copied' : 'Copy'}
            </button>
          )}
        </div>
        <div className="pane-body">
          {loading ? (
            <div className="empty-state">
              <span className="spinner" style={{ width: 28, height: 28, borderWidth: 3 }} />
              <span style={{ marginTop: 12, fontWeight: 500 }}>
                {mode === 'check' ? `Running ${maxExamples} Hypothesis examples…` : 'Translating…'}
              </span>
              {mode === 'check' && (
                <>
                  <span style={{ fontSize: '0.85rem', color: 'var(--text-muted)', marginTop: 8 }}>
                    Estimated time: {getEstimatedTime()}
                  </span>
                  <span style={{ fontSize: '0.75rem', color: 'var(--text-muted)', marginTop: 4, fontStyle: 'italic' }}>
                    First request may take 30-60s (cold start)
                  </span>
                  <div style={{ width: 200, marginTop: 16 }}>
                    <div className="progress-bar-wrap"><div className="progress-bar-fill" style={{ width: '100%' }} /></div>
                  </div>
                </>
              )}
            </div>
          ) : mode === 'translate' ? (
            python ? (
              <pre className="output-code">{python}</pre>
            ) : error ? (
              <ResultPanel type="error" message={error} />
            ) : (
              <div className="empty-state">
                <span className="icon">🐍</span>
                <span>Generated Python will appear here.<br />Click ⚡ Translate to begin.</span>
              </div>
            )
          ) : (
            checkResult ? (
              <ResultPanel type="check" checkResult={checkResult} />
            ) : error ? (
              <ResultPanel type="error" message={error} />
            ) : (
              <div className="empty-state">
                <span className="icon">🧪</span>
                <span>Verification results appear here.<br />Click 🧪 Verify to run the equivalence check.</span>
              </div>
            )
          )}
        </div>
      </div>
    </div>
  )
}
