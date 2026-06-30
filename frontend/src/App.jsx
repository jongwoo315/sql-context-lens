import { useEffect, useMemo, useState } from 'react'
import './App.css'

const API_BASE = 'http://localhost:8000'
const DEFAULT_QUESTION = 'Show monthly paid revenue by region for the last 12 months'

function Stat({ label, value }) {
  return (
    <div className="stat-card">
      <span>{label}</span>
      <strong>{value}</strong>
    </div>
  )
}

function Section({ title, children, subtitle }) {
  return (
    <section className="panel">
      <div className="section-head">
        <div>
          <h2>{title}</h2>
          {subtitle ? <p>{subtitle}</p> : null}
        </div>
      </div>
      {children}
    </section>
  )
}

export default function App() {
  const [question, setQuestion] = useState(DEFAULT_QUESTION)
  const [analysis, setAnalysis] = useState(null)
  const [sqlDraft, setSqlDraft] = useState('')
  const [debugResult, setDebugResult] = useState(null)
  const [evals, setEvals] = useState(null)
  const [loading, setLoading] = useState(false)
  const [debugging, setDebugging] = useState(false)
  const [error, setError] = useState('')

  const stats = useMemo(() => {
    if (!evals) return []
    return [
      { label: 'Eval cases', value: evals.total_cases },
      { label: 'Retrieval hits', value: `${evals.retrieval_hits}/${evals.total_cases}` },
      { label: 'SQL hits', value: `${evals.sql_hits}/${evals.total_cases}` },
      { label: 'Failure buckets', value: Object.keys(evals.bucket_counts).length },
    ]
  }, [evals])

  async function fetchEvals() {
    const response = await fetch(`${API_BASE}/api/evals`)
    if (!response.ok) throw new Error('Failed to load evals')
    const payload = await response.json()
    setEvals(payload)
  }

  async function analyze() {
    setLoading(true)
    setError('')
    try {
      const response = await fetch(`${API_BASE}/api/analyze`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ question }),
      })
      if (!response.ok) throw new Error('Failed to analyze question')
      const payload = await response.json()
      setAnalysis(payload)
      setSqlDraft(payload.generated_sql.sql)
      setDebugResult(null)
      await fetchEvals()
    } catch (err) {
      setError(err.message)
    } finally {
      setLoading(false)
    }
  }

  async function debugSql() {
    setDebugging(true)
    setError('')
    try {
      const response = await fetch(`${API_BASE}/api/debug-sql`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ question, sql: sqlDraft }),
      })
      if (!response.ok) throw new Error('Failed to debug SQL')
      const payload = await response.json()
      setDebugResult(payload)
    } catch (err) {
      setError(err.message)
    } finally {
      setDebugging(false)
    }
  }

  useEffect(() => {
    analyze()
  }, [])

  return (
    <div className="app-shell">
      <header className="hero panel">
        <div>
          <span className="eyebrow">Portfolio artifact for practical data-service AI</span>
          <h1>SQL Context Lens</h1>
          <p>
            Make Text-to-SQL context construction visible: rank schema evidence, show join paths,
            generate grounded SQL, and bucket failures before they reach production.
          </p>
        </div>
        <div className="hero-grid">
          <Stat label="Signal" value="Text-to-SQL + Eval" />
          <Stat label="Core skill" value="Schema retrieval" />
          <Stat label="API" value="FastAPI" />
          <Stat label="Guardrail" value="Tenant/time scope" />
        </div>
      </header>

      <Section
        title="Question"
        subtitle="Use a production-style analytics question and inspect how retrieval + grounding behave."
      >
        <div className="composer">
          <textarea value={question} onChange={(event) => setQuestion(event.target.value)} rows={4} />
          <div className="button-row">
            <button onClick={analyze} disabled={loading}>{loading ? 'Analyzing…' : 'Analyze question'}</button>
            <button className="secondary" onClick={() => setQuestion(DEFAULT_QUESTION)}>Reset example</button>
          </div>
          {error ? <p className="error-text">{error}</p> : null}
        </div>
      </Section>

      {analysis ? (
        <>
          <div className="grid two-col">
            <Section title="Ranked tables" subtitle="The backend scores schema candidates before generating SQL.">
              <div className="list-grid">
                {analysis.ranked_tables.map((item) => (
                  <article className="mini-card" key={item.table}>
                    <div className="row-between">
                      <strong>{item.table}</strong>
                      <span>{item.score.toFixed(2)}</span>
                    </div>
                    <p>{item.rationale}</p>
                    <small>{item.matched_terms.join(', ') || 'heuristic match'}</small>
                  </article>
                ))}
              </div>
            </Section>

            <Section title="Ranked columns" subtitle="Column-level hints expose why the generated SQL chose specific fields.">
              <div className="list-grid compact">
                {analysis.ranked_columns.map((item) => (
                  <article className="mini-card" key={`${item.table}.${item.column}`}>
                    <div className="row-between">
                      <strong>{item.table}.{item.column}</strong>
                      <span>{item.score.toFixed(2)}</span>
                    </div>
                    <p>{item.rationale}</p>
                  </article>
                ))}
              </div>
            </Section>
          </div>

          <div className="grid two-col">
            <Section title="Join path" subtitle="A visible join plan makes schema reasoning reviewable.">
              <ol className="join-list">
                {analysis.join_path.length ? analysis.join_path.map((step) => (
                  <li key={`${step.from_table}-${step.to_table}`}>{step.from_table} → {step.to_table} <code>{step.join_on}</code></li>
                )) : <li>No explicit join path was needed for the top-ranked context.</li>}
              </ol>
            </Section>

            <Section title="Grounding notes" subtitle="These citations show what evidence the SQL was grounded on.">
              <div className="list-grid compact">
                {analysis.grounding.map((item) => (
                  <article className="mini-card" key={`${item.source}-${item.evidence}`}>
                    <strong>{item.source}</strong>
                    <p>{item.evidence}</p>
                  </article>
                ))}
              </div>
            </Section>
          </div>

          <Section title="Generated SQL + debugger" subtitle="Edit the SQL if you want, then run the debugger to surface context-construction failures.">
            <textarea className="code-box" value={sqlDraft} onChange={(event) => setSqlDraft(event.target.value)} rows={16} />
            <div className="button-row">
              <button onClick={debugSql} disabled={debugging}>{debugging ? 'Debugging…' : 'Debug SQL'}</button>
            </div>
            <div className="chip-row">
              {analysis.warnings.map((warning) => (
                <span className="chip warning" key={`${warning.code}-${warning.message}`}>{warning.code}</span>
              ))}
            </div>
            {debugResult ? (
              <div className="debug-panel">
                <div>
                  <h3>Failure buckets</h3>
                  <div className="chip-row">
                    {debugResult.failure_buckets.length ? debugResult.failure_buckets.map((bucket) => (
                      <span className="chip" key={bucket}>{bucket}</span>
                    )) : <span className="chip ok">No failure buckets</span>}
                  </div>
                </div>
                <div className="list-grid compact">
                  {debugResult.warnings.map((warning) => (
                    <article className="mini-card" key={`${warning.code}-${warning.message}`}>
                      <strong>{warning.code}</strong>
                      <p>{warning.message}</p>
                    </article>
                  ))}
                </div>
              </div>
            ) : null}
          </Section>
        </>
      ) : null}

      <Section title="Built-in evals" subtitle="The API ships with representative cases to make retrieval and SQL quality measurable.">
        <div className="stats-grid">
          {stats.map((item) => <Stat key={item.label} label={item.label} value={item.value} />)}
        </div>
        {evals ? (
          <div className="eval-list">
            {evals.cases.map((item) => (
              <article className="mini-card" key={item.name}>
                <div className="row-between">
                  <strong>{item.name}</strong>
                  <span>{item.table_hit && item.sql_fragments_hit ? 'pass' : 'review'}</span>
                </div>
                <p>{item.question}</p>
                <small>Missing tables: {item.missing_tables.join(', ') || 'none'}</small>
                <small>Missing SQL fragments: {item.missing_sql_fragments.join(', ') || 'none'}</small>
              </article>
            ))}
          </div>
        ) : <p className="muted">Run an analysis to load eval telemetry.</p>}
      </Section>
    </div>
  )
}
