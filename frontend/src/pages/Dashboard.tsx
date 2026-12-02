import { SAMPLES } from '../api/samples'

interface Props {
  onOpenSample: (id: string) => void
  onOpenEditor: () => void
}

const features = [
  { icon: '⚙️', title: 'COBOL Lexer & Parser', desc: 'Full tokeniser and recursive-descent parser for the supported COBOL subset.' },
  { icon: '🔍', title: 'Semantic Analysis', desc: 'PIC field type checking, undeclared-name detection, and arithmetic type validation.' },
  { icon: '🐍', title: 'Python Code Generator', desc: 'Emits readable, PEP-8 indented Python using decimal.Decimal for all numeric operations.' },
  { icon: '🧪', title: 'Hypothesis Equivalence Engine', desc: 'Runs thousands of generated inputs through both cobc binary and translated Python. Reports zero mismatches or a minimal counterexample.' },
  { icon: '📐', title: 'Probe-Verified Runtime', desc: 'Every truncation, rounding and display rule is derived from 17 empirical GnuCOBOL probes.' },
  { icon: '🚀', title: 'FastAPI + Docker', desc: 'REST API for translation and verification. Containerised with GnuCOBOL 3.2 installed.' },
]

export default function Dashboard({ onOpenSample, onOpenEditor }: Props) {
  return (
    <div className="dashboard">
      <div className="hero">
        <h1>COBOL lives again.<br />In Python.</h1>
        <p>
          REANIMATOR translates a defined subset of legacy COBOL into readable Python,
          then <strong>proves equivalence</strong> by running both implementations against
          thousands of generated inputs using GnuCOBOL as the reference.
        </p>
        <div style={{ display: 'flex', gap: 12, marginTop: 24, flexWrap: 'wrap' }}>
          <button className="btn btn-primary" onClick={onOpenEditor} style={{ fontSize: '0.95rem', padding: '10px 20px' }}>
            Open Translator →
          </button>
          <button className="btn btn-ghost" onClick={() => onOpenSample('interest')} style={{ fontSize: '0.95rem', padding: '10px 20px' }}>
            Try a Sample
          </button>
        </div>
      </div>

      <section style={{ marginBottom: 40 }}>
        <h2 style={{ fontSize: '0.75rem', fontFamily: 'var(--font-mono)', color: 'var(--text-muted)', letterSpacing: '1.5px', textTransform: 'uppercase', marginBottom: 16 }}>
          How it works
        </h2>
        <div style={{ background: 'var(--bg-800)', border: '1px solid var(--border)', borderRadius: 'var(--radius)', padding: '16px 20px', fontFamily: 'var(--font-mono)', fontSize: '0.82rem', color: 'var(--text-secondary)', overflowX: 'auto', whiteSpace: 'nowrap' }}>
          <span style={{ color: 'var(--accent)' }}>COBOL source</span>
          {' → '}
          <span style={{ color: 'var(--text-primary)' }}>Lexer</span>
          {' → '}
          <span style={{ color: 'var(--text-primary)' }}>Parser</span>
          {' → '}
          <span style={{ color: 'var(--text-primary)' }}>Semantic Analysis</span>
          {' → '}
          <span style={{ color: 'var(--text-primary)' }}>Code Generator</span>
          {' → '}
          <span style={{ color: '#3fb950' }}>Python module</span>
          {'  ⟹  '}
          <span style={{ color: 'var(--yellow)' }}>Equivalence Engine</span>
          {' (Hypothesis × GnuCOBOL)'}
        </div>
      </section>

      <section style={{ marginBottom: 48 }}>
        <h2 style={{ fontSize: '0.75rem', fontFamily: 'var(--font-mono)', color: 'var(--text-muted)', letterSpacing: '1.5px', textTransform: 'uppercase', marginBottom: 16 }}>
          Features
        </h2>
        <div className="feature-grid">
          {features.map(f => (
            <div key={f.title} className="feature-card">
              <div className="icon">{f.icon}</div>
              <h3>{f.title}</h3>
              <p>{f.desc}</p>
            </div>
          ))}
        </div>
      </section>

      <section>
        <h2 style={{ fontSize: '0.75rem', fontFamily: 'var(--font-mono)', color: 'var(--text-muted)', letterSpacing: '1.5px', textTransform: 'uppercase', marginBottom: 16 }}>
          Verified sample programs
        </h2>
        <div className="sample-grid">
          {SAMPLES.map(s => (
            <button key={s.id} className="sample-card" onClick={() => onOpenSample(s.id)}>
              <div className="sample-card-header">
                <h3>{s.name}</h3>
                {s.verified && <span className="verified-badge">✓ verified</span>}
              </div>
              <p>{s.description}</p>
              <div className="sample-card-footer">Load in Translator →</div>
            </button>
          ))}
        </div>
      </section>
    </div>
  )
}
