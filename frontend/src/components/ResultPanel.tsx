import { CheckResponse } from '../api/client'

interface ErrorProps {
  type: 'error'
  message: string
  checkResult?: never
}

interface CheckProps {
  type: 'check'
  checkResult: CheckResponse
  message?: never
}

type Props = ErrorProps | CheckProps

export default function ResultPanel({ type, message, checkResult }: Props) {
  if (type === 'error') {
    return (
      <div>
        <div className="result-banner error">
          <span>⚠</span> Translation / Verification Error
        </div>
        <div className="result-body">
          <div className="result-section">
            <h4>Error</h4>
            <pre>{message}</pre>
          </div>
        </div>
      </div>
    )
  }

  if (checkResult.result === 'ok') {
    return (
      <div>
        <div className="result-banner ok">
          <span>✓</span> Equivalence Verified
        </div>
        <div className="result-body">
          <div className="result-section">
            <h4>Result</h4>
            <pre>All Hypothesis examples passed.{'\n'}The translated Python is behaviourally equivalent to the COBOL source.</pre>
          </div>
        </div>
      </div>
    )
  }

  // Mismatch
  return (
    <div>
      <div className="result-banner mismatch">
        <span>✗</span> Mismatch Found
      </div>
      <div className="result-body">
        <div className="result-section">
          <h4>Minimal counterexample inputs</h4>
          <pre>{checkResult.inputs.join('\n')}</pre>
        </div>
        <div className="result-section">
          <h4>GnuCOBOL output</h4>
          <pre>{checkResult.cobc_stdout || '(empty)'}</pre>
        </div>
        <div className="result-section">
          <h4>Translated Python output</h4>
          <pre>{checkResult.python_stdout || '(empty)'}</pre>
        </div>
      </div>
    </div>
  )
}
