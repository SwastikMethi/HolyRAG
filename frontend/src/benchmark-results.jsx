import { useState } from 'react'
import { AnswerText, sourceLink } from './answer'

const methods = { semantic: 'Semantic', hybrid: 'Hybrid' }
const dimensions = { correctness: 'Correctness', citation_support: 'Citation support' }
const stages = [
  { key: 'after_minilm', label: 'After MiniLM', cutoff: '@5' },
  { key: 'llama_context', label: 'Model prompt', cutoff: '_all' },
]
const timingNames = { retrieval: 'Retrieval', generation: 'Generation', total: 'Total' }
const metricNames = { precision: 'Precision', recall: 'Recall' }
const ranks = { qdrant_rank: 'Qdrant', bm25_rank: 'BM25', fused_rank: 'Fused', minilm_rank: 'MiniLM', llama_position: 'Prompt' }
const corpusNames = { gita: 'Bhagavad Gita', quran: 'Quran', bible: 'Bible' }
const missing = '—'

const percent = (value) => Number.isFinite(value) ? `${(value * 100).toFixed(1)}%` : missing
const seconds = (value) => Number.isFinite(value) ? `${value.toFixed(2)} s` : missing
const score = (value) => Number.isFinite(value) ? `${value.toFixed(2)} / 2` : missing

function totalTime(timings) {
  if (Number.isFinite(timings?.total)) return timings.total
  if (Number.isFinite(timings?.retrieval) && Number.isFinite(timings?.generation)) return timings.retrieval + timings.generation
  return null
}

function ComparisonTable({ label, rows }) {
  return <table className="benchmark-table">
    <caption className="sr-only">{label}</caption>
    <thead><tr><th scope="col">Measure</th>{Object.values(methods).map((name) => <th key={name} scope="col">{name}</th>)}</tr></thead>
    <tbody>{rows.map(([name, ...values]) => <tr key={name}>
      <th scope="row">{name}</th>{values.map((value, index) => <td key={index}>{value}</td>)}
    </tr>)}</tbody>
  </table>
}

const methodKeys = Object.keys(methods)

export function BenchmarkSummary({ summary, manual }) {
  if (!summary) return null
  const comparison = summary.comparison?.overall
  const exact = summary.exact_lookup
  const durations = comparison?.durations ?? comparison?.seconds
  const retrievalRows = stages.flatMap(({ key, label, cutoff }) => Object.entries(metricNames).map(([metric, name]) => [
    `${label} ${name}${cutoff === '@5' ? cutoff : ''}`,
    ...methodKeys.map((method) => percent(comparison?.stages?.[key]?.[method]?.[metric + cutoff])),
  ]))
  const rerankedPairs = comparison?.stages?.after_minilm?.paired
  const gradedPairs = manual?.paired_reviewed ?? 0
  const ungraded = manual?.pending ?? 0
  const timingRows = Object.entries(timingNames).map(([key, name]) => [name, ...methodKeys.map((method) =>
    seconds(key === 'total' && !comparison?.durations ? totalTime(durations?.[method]) : durations?.[method]?.[key]))])
  const gradeRows = Object.entries(dimensions).map(([key, name]) => [name, ...methodKeys.map((method) =>
    score(manual?.methods?.[method]?.paired_means?.[key]))])

  return <details className="benchmark-summary" open>
    <summary><h3>Run summary</h3></summary>
    <div className="benchmark-summary-grid">
      <section aria-label="Paired retrieval"><h4>Paired retrieval</h4>
        <p>{comparison?.paired ?? 0} of {comparison?.attempted ?? 0} attempted comparisons paired</p>
        <ComparisonTable label="Paired retrieval measures" rows={retrievalRows} />
        {rerankedPairs < comparison?.paired && <p>{rerankedPairs} {rerankedPairs === 1 ? 'pair' : 'pairs'} contributed to the after-MiniLM scores.</p>}
      </section>
      <section aria-label="Paired timing"><h4>Paired timing</h4>
        <p>{comparison?.durations ? 'Median seconds per answer' : 'Mean seconds per answer'}</p>
        <ComparisonTable label="Paired timing measures" rows={timingRows} />
      </section>
      <section aria-label="Manual review"><h4>Manual review</h4>
        <p>{gradedPairs} {gradedPairs === 1 ? 'pair' : 'pairs'} graded, {ungraded} {ungraded === 1 ? 'answer' : 'answers'} pending</p>
        <ComparisonTable label="Mean scores for paired reviews" rows={gradeRows} />
      </section>
    </div>
    <p className="benchmark-exact-total"><strong>Exact-reference checks</strong> {exact?.passed ?? 0} of {exact?.attempted ?? 0} attempted passed</p>
  </details>
}

export function RunSettings({ settings, readonly }) {
  if (!settings) return null
  const fields = [
    ['Provider', settings.provider],
    ['Answer model', settings.chat_model],
    ['Embedding model', settings.embedding_model],
    ['Reranker', settings.reranker_model],
    ['Maximum output tokens', settings.max_output_tokens],
    ['Context window', settings.context_window],
    ['Method order', settings.method_order === 'alternating' ? 'Alternating' : readonly ? 'Fixed, Semantic first' : settings.method_order],
    ['Temperature', settings.temperature],
    ['Threads', settings.threads],
  ]
  return <details className="benchmark-settings">
    <summary>Run settings</summary>
    <dl>{fields.filter(([, value]) => value != null).map(([label, value]) => <div key={label}>
      <dt>{label}</dt><dd>{value}</dd>
    </div>)}</dl>
  </details>
}

function Citations({ citations, evidence }) {
  return <section className="benchmark-result-section">
    <h5>Citations <span>{citations.length}</span></h5>
    {citations.length ? <ol className="benchmark-citations">
      {citations.map((citation) => {
        const text = citation.text ?? evidence.find((row) => row.llama_position === citation.number)?.text
        return <li key={citation.number} value={citation.number}>
          <strong>{citation.reference}</strong>
          {text && <blockquote>{text}</blockquote>}
          <SourceLinks urls={citation.urls} />
        </li>
      })}
    </ol> : <p>No citations in this answer.</p>}
  </section>
}

function SourceLinks({ urls = [] }) {
  return urls.map((url, index) => {
    const href = sourceLink(url)
    return href && <a key={`${url}-${index}`} href={href} target="_blank" rel="noreferrer">
      {index ? 'Open verse source' : 'Open source'} <span aria-hidden="true">↗</span>
    </a>
  })
}

function RetrievedPassages({ evidence, method }) {
  if (!evidence.length) return <section className="benchmark-result-section">
    <h5>Retrieved passages <span>0</span></h5><p>No passages were retrieved.</p>
  </section>
  const fields = method === 'exact' ? ['llama_position'] : method === 'semantic'
    ? ['qdrant_rank', 'minilm_rank', 'llama_position'] : Object.keys(ranks)
  const grid = `rank-grid ${method}`
  return <details className="benchmark-result-section benchmark-passages">
    <summary>Retrieved passages <span>{evidence.length}</span></summary>
    <div className={`rank-header ${grid}`} aria-hidden="true">
      <span>Passage</span>{fields.map((field) => <span key={field}>{ranks[field]}</span>)}
    </div>
    {evidence.map((row, index) => <details key={`${row.point_id ?? row.reference}-${index}`}
      className={row.llama_position == null ? 'passage' : 'passage forwarded'}>
      <summary className={grid} aria-label={[row.reference, row.rank_scope && corpusNames[row.rank_scope],
        ...fields.filter((field) => row[field] != null).map((field) => `${ranks[field]} ${row[field]}`)].filter(Boolean).join(', ')}>
        <span className="passage-reference">{row.reference}
          {row.rank_scope && <small>{corpusNames[row.rank_scope] ?? row.rank_scope}</small>}
        </span>
        {fields.map((field) => <span key={field} className={field === 'llama_position' && row[field] != null ? 'prompt-position' : undefined}>
          {row[field] ?? missing}
        </span>)}
      </summary>
      <div className="passage-detail"><blockquote>{row.text}</blockquote><SourceLinks urls={row.urls} /></div>
    </details>)}
  </details>
}

function Review({ method, review, readonly, rubric, onSave }) {
  const [scores, setScores] = useState(review.scores)
  const [saving, setSaving] = useState(false)
  const [message, setMessage] = useState('')
  const [error, setError] = useState('')
  const entries = Object.entries(dimensions)

  function edit(dimension, change) {
    setScores((value) => ({ ...value, [dimension]: { ...value[dimension], ...change } }))
    setMessage('')
    setError('')
  }

  async function save(event) {
    event.preventDefault()
    setSaving(true)
    setError('')
    try {
      const updated = Object.fromEntries(entries.map(([key]) => [key, {
        score: scores[key].score, reason: scores[key].score === null ? '' : scores[key].reason.trim(),
      }]))
      await onSave(method, review.answer_sha256, updated)
      setScores(updated)
      setMessage('Review saved.')
    } catch (failure) {
      setError(failure.message)
    } finally {
      setSaving(false)
    }
  }

  return <section className="benchmark-result-section benchmark-review">
    <h5>Manual review</h5>
    <details className="benchmark-rubric"><summary>Scoring rubric</summary>
      {entries.map(([key, name]) => <div key={key}><strong>{name}</strong>
        <dl>{Object.entries(rubric?.[key] ?? {}).map(([number, text]) => <div key={number}><dt>{number}</dt><dd>{text}</dd></div>)}</dl>
      </div>)}
    </details>
    {readonly ? <dl className="benchmark-archived-scores">
      {entries.map(([key, name]) => <div key={key}><dt>{name} {scores[key].score === null ? '· Ungraded' : `· ${scores[key].score} / 2`}</dt>
        {scores[key].reason && <dd>{scores[key].reason}</dd>}
      </div>)}
    </dl> : <form onSubmit={save} aria-label={`${methods[method]} manual review`}>
      <fieldset disabled={saving}>
        {entries.map(([key, name]) => {
          const fieldId = `benchmark-${method}-${key}`
          return <div key={key} className="benchmark-review-field">
            <div className="benchmark-review-label">
              <label htmlFor={fieldId}>{name}</label>
              <select id={fieldId} value={scores[key].score ?? ''} onChange={(event) => edit(key, {
                score: event.target.value === '' ? null : Number(event.target.value),
              })}>
                <option value="">Ungraded</option>
                {[0, 1, 2].map((value) => <option value={value} key={value}>{value} / 2</option>)}
              </select>
            </div>
            <label htmlFor={`${fieldId}-reason`} className="sr-only">{name} reason</label>
            <textarea id={`${fieldId}-reason`} rows={2} value={scores[key].reason} placeholder="Reason for score" required={scores[key].score !== null}
              maxLength={2000} onChange={(event) => edit(key, { reason: event.target.value })} />
          </div>
        })}
        <button className="new-chat" type="submit" disabled={saving || entries.some(([key]) =>
          scores[key].score !== null && !scores[key].reason.trim())}>{saving ? 'Saving…' : 'Save review'}</button>
      </fieldset>
      {message && <p role="status">{message}</p>}
      {error && <p className="error" role="alert">{error}</p>}
    </form>}
  </section>
}

function MethodResult({ method, result, review, readonly, rubric, onSave }) {
  const name = methods[method] ?? 'Exact lookup'
  const citations = result?.citations ?? []
  const evidence = result?.evidence ?? []
  return <section className="benchmark-method" aria-label={name}>
    <h4>{name}</h4>
    {!result ? <p className="benchmark-message">No result for this method.</p> : <>
      {result.error && <p className="error" role="alert">{result.error}</p>}
      {result.seconds && <dl className="answer-timings benchmark-timings" aria-label={`${name} timings`}>
        {Object.entries(timingNames).map(([key, label]) => <div key={key}>
          <dt>{label}</dt><dd>{seconds(key === 'total' ? totalTime(result.seconds) : result.seconds[key])}</dd>
        </div>)}
      </dl>}
      {method !== 'exact' && !result.error && <table className="benchmark-table benchmark-stage-table">
        <caption className="sr-only">{name} retrieval measures</caption>
        <thead><tr><th scope="col">Retrieval stage</th>{Object.values(metricNames).map((label) => <th key={label} scope="col">{label}</th>)}</tr></thead>
        <tbody>{stages.map(({ key, label, cutoff }) => <tr key={key}>
          <th scope="row">{label}{cutoff === '@5' ? ' (top 5)' : ''}</th>{Object.keys(metricNames).map((metric) => <td key={metric}>
            {percent(result.metrics?.[key]?.[metric + cutoff])}
          </td>)}
        </tr>)}</tbody>
      </table>}
      {result.answer && <div className="answer benchmark-answer"><AnswerText answer={result.answer} citations={citations} /></div>}
      {Boolean(result.notices?.length) && <div className="notices">{result.notices.map((note) => <p key={note}>{note}</p>)}</div>}
      {!result.error && <Citations citations={citations} evidence={evidence} />}
      <RetrievedPassages evidence={evidence} method={method} />
      {review && <Review key={review.answer_sha256} method={method} review={review}
        readonly={readonly} rubric={rubric} onSave={onSave} />}
    </>}
  </section>
}

export function CaseResult({ detail, status, readonly, rubric, onSave }) {
  const { case: item, result, reviews } = detail
  const exact = item.category === 'exact'
  return <>
    {!!item.expected_facts?.length && <section className="benchmark-facts">
      <h4>Expected facts</h4><ul>{item.expected_facts.map((fact) => <li key={fact}>{fact}</li>)}</ul>
    </section>}
    {result?.error && <p className="error" role="alert">{result.error}</p>}
    {!result ? <p className="benchmark-message" role="status">{status === 'Running' ? 'This case is running.' : 'Results will appear after this case runs.'}</p>
      : exact ? <>
        {result.metrics && <div className="benchmark-exact-result">
          <strong data-status={result.metrics.passed ? 'passed' : 'failed'}>{result.metrics.passed ? 'Passed' : 'Failed'}</strong>
          <span>Expected verse coverage {percent(result.metrics.gold_recall)}</span>
          {result.metrics.extra_verses?.length > 0 && <span>Extra verses {result.metrics.extra_verses.map(([, book, chapter, verse]) =>
            `${book} ${chapter}:${verse}`).join(', ')}</span>}
        </div>}
        {result.result && <MethodResult method="exact" result={result.result} />}
      </> : result.results && <div className="benchmark-methods">
        {methodKeys.map((method) => <MethodResult key={method} method={method} result={result.results[method]}
          review={reviews?.[method]} readonly={readonly} rubric={rubric} onSave={onSave} />)}
      </div>}
  </>
}
