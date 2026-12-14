import { Fragment, useEffect, useRef, useState } from 'react'
import { createRoot } from 'react-dom/client'
import { AnswerText, sourceLink } from './answer'
import { askScripture, benchmarkRequest } from './api'
import { Benchmark } from './benchmark'
import './styles.css'

const examples = [
  { title: 'Explain two verses', query: 'What do Gita 1:7 and 16:6 mean?' },
  { title: 'Read a passage', query: 'What does John 3:16–18 say?' },
  { title: 'Compare a theme', query: 'Compare what the Gita and Quran say about self-control.' },
]

const phases = { lookup: 'Looking up passages', reranking: 'Reranking with MiniLM',
  answering: 'Writing the answer' }
const scriptures = { gita: 'Bhagavad Gita', quran: 'Quran', bible: 'Bible' }
const methods = { semantic: 'Semantic', hybrid: 'Hybrid' }
const rankLabels = { qdrant_rank: 'Qdrant', bm25_rank: 'BM25', fused_rank: 'Fused',
  minilm_rank: 'MiniLM', llama_position: 'Prompt' }
const rankFields = {
  exact: ['llama_position'],
  semantic: ['qdrant_rank', 'minilm_rank', 'llama_position'],
  hybrid: Object.keys(rankLabels),
}

function CitationLinks({ citations }) {
  if (!citations.length) return null
  return <div className="answer-sources" aria-label="Sources">
    {citations.flatMap((citation) => citation.urls.flatMap((url, index) => {
      const href = sourceLink(url)
      return href ? [
        <a key={citation.number + url} href={href} target="_blank" rel="noreferrer">
          <span className="source-number">{citation.number}</span>
          {index === 0 ? citation.reference : 'Verse source'} <span aria-hidden="true">↗</span>
        </a>,
      ] : []
    }))}
  </div>
}

function Progress({ phase }) {
  return <p className="progress" role="status"><span aria-hidden="true" />{phases[phase] ?? phases.lookup}…</p>
}

function Evidence({ turn, showingEarlier, method, onMethodChange }) {
  const isComparison = turn?.mode === 'comparison'
  const result = isComparison ? turn.results[method] : turn
  const rows = result?.evidence ?? []
  const isExact = result?.mode === 'exact'
  const hasResult = result?.mode || result?.error
  const rankMode = isExact ? 'exact' : method
  const ranks = rankFields[rankMode]
  const grid = `rank-grid ${rankMode}`
  const sent = rows.filter((row) => row.llama_position != null).length
  return <aside id="turn-evidence" className="evidence" aria-labelledby="evidence-title">
    <header className="evidence-heading">
      <div>
        <h2 id="evidence-title" tabIndex={-1}>Evidence</h2>
        <p>{showingEarlier ? 'Earlier answer' : 'Sources and passage rankings'}</p>
      </div>
      {rows.length > 0 && <span className="evidence-count">{rows.length} {isExact ? 'verses' : 'passages'}</span>}
    </header>
    {isComparison && <div className="evidence-methods" role="group" aria-label="Evidence method">
      {Object.entries(methods).map(([key, name]) => <button key={key} type="button"
        aria-pressed={method === key} onClick={() => onMethodChange(key)}>{name}</button>)}
    </div>}
    <div className="evidence-scroll" key={`${turn?.id}-${method}`}>
      {!hasResult && <div className="evidence-empty">
        <div className="margin-mark" aria-hidden="true"><i /><i /><i /></div>
        <p>{turn?.phase || isComparison ? 'Finding evidence for your question.' : 'Ask a question to see its evidence.'}</p>
        <dl>
          <div><dt>Qdrant</dt><dd>Ranks passages by similarity.</dd></div>
          {isComparison && method === 'hybrid' && <>
            <div><dt>BM25</dt><dd>Ranks passages by matching words.</dd></div>
            <div><dt>Fused</dt><dd>Combines the Qdrant and BM25 ranks.</dd></div>
          </>}
          <div><dt>MiniLM</dt><dd>Reranks them for the question.</dd></div>
          <div><dt>Prompt</dt><dd>Shows which passages enter the prompt.</dd></div>
        </dl>
      </div>}
      {hasResult && <>
        <div className="evidence-summary">
          <span>{isExact ? 'Exact lookup' : `${methods[method]} search`}</span>
          <span>{sent} sent to model</span>
        </div>
        {!!result.notices?.length && <div className="notices">
          {result.notices.map((note, index) => <p key={index}>{note}</p>)}
        </div>}
        {!!rows.length && <div className={'rank-header ' + grid} aria-hidden="true">
          <span>Passage</span>{ranks.map((field) => <span key={field}>{rankLabels[field]}</span>)}
        </div>}
        {rows.map((row, index) => {
          const label = [row.reference, ...ranks.filter((field) => row[field] != null).map((field) =>
            `${rankLabels[field]} ${field === 'llama_position' ? 'position' : 'rank'} ${row[field]}`)].join(', ')
          return <Fragment key={`${row.point_id ?? row.reference}-${index}`}>
            {row.rank_scope && row.rank_scope !== rows[index - 1]?.rank_scope && (
              <p className="scope-label">{scriptures[row.rank_scope]}</p>
            )}
            <details className={row.llama_position != null ? 'passage forwarded' : 'passage'}>
              <summary className={grid} aria-label={label}>
                <span className="passage-reference">{row.reference}</span>
                {ranks.map((field) => <span key={field}
                  className={field === 'llama_position' && row[field] != null ? 'prompt-position' : undefined}>
                  {row[field] == null ? '–' : field === 'llama_position' ? '#' + row[field] : row[field]}
                </span>)}
              </summary>
              <div className="passage-detail">
                <blockquote>{row.text}</blockquote>
                {row.urls.map((url, number) => sourceLink(url) && (
                  <a key={url} href={sourceLink(url)} target="_blank" rel="noreferrer">
                    {number === 0 ? 'Open source' : 'Open verse source'} <span aria-hidden="true">↗</span>
                  </a>
                ))}
              </div>
            </details>
          </Fragment>
        })}
        {!rows.length && <p className="empty-results">There are no passages to display for this turn.</p>}
      </>}
    </div>
  </aside>
}

function AnswerContent({ result }) {
  if (!result?.error && result?.answer == null) return <Progress phase={result?.phase} />
  return <>
    {result.error ? <p className="error" role="alert">{result.error}</p>
      : <AnswerText answer={result.answer} citations={result.citations} />}
    <CitationLinks citations={result.citations ?? []} />
  </>
}

function Turn({ turn, activeId, activeMethod, onEvidence }) {
  const isComparison = turn.mode === 'comparison'
  function evidenceButton(method) {
    return <button className="view-evidence" aria-pressed={activeId === turn.id && activeMethod === method}
      aria-controls="turn-evidence" aria-label={method && `View evidence for ${methods[method]}`}
      onClick={() => onEvidence(turn.id, method)}>View evidence</button>
  }
  return <article className={isComparison ? 'turn turn-comparison' : 'turn'}>
    <p className="user-message">{turn.question}</p>
    {isComparison ? <div className="comparison-answers">
      {Object.entries(methods).map(([method, name]) => {
        const result = turn.results[method]
        const titleId = `${method}-${turn.id}`
        const seconds = result?.seconds
        return <section key={method} className="answer comparison-answer" aria-labelledby={titleId}>
          <h3 id={titleId}>{name}</h3>
          {seconds && !result.error && <dl className="answer-timings" aria-label="Backend timings">
            <div>
              <dt>Generation</dt>
              <dd>{seconds.generation > 0 ? `${seconds.generation.toFixed(2)} s` : 'Skipped'}</dd>
            </div>
            <div>
              <dt>Search + rerank</dt>
              <dd>{seconds.retrieval.toFixed(2)} s</dd>
            </div>
          </dl>}
          <AnswerContent result={result} />
          {result?.evidence && evidenceButton(method)}
        </section>
      })}
    </div> : turn.answer == null ? <Progress phase={turn.phase} /> : <div className="answer">
      <AnswerContent result={turn} />
      {evidenceButton(null)}
    </div>}
  </article>
}

function updatePendingTurn(turn, { type, method, ...data }) {
  if (type === 'comparison') return { ...turn, mode: 'comparison', results: {} }
  if (!['status', 'evidence', 'result'].includes(type)) return turn
  if (!method) return { ...turn, ...data }
  return {
    ...turn,
    results: { ...turn.results, [method]: { ...turn.results[method], ...data } },
  }
}

function historyFor(turns) {
  return turns.flatMap((turn) => {
    const result = turn.mode === 'comparison'
      ? turn.results.semantic
      : turn
    const question = { role: 'user', content: turn.question }
    if (!result?.answer || result.error) return [question]
    return [
      question,
      { role: 'assistant', content: [result.answer, ...result.citations.map((c) => c.reference)].join('\n').slice(0, 8000) },
    ]
  }).slice(-12)
}

function App() {
  const [benchmarkOpen, setBenchmarkOpen] = useState(window.location.hash === '#benchmark')
  const [benchmarkCatalog, setBenchmarkCatalog] = useState(null)
  const model = benchmarkCatalog?.active_model
  const [catalogError, setCatalogError] = useState('')
  const [catalogVersion, setCatalogVersion] = useState(0)
  const [turns, setTurns] = useState([])
  const [draft, setDraft] = useState('')
  const [pending, setPending] = useState(null)
  const [viewed, setViewed] = useState(null)
  const [error, setError] = useState('')
  const scroll = useRef(null)
  const composer = useRef(null)
  const inFlight = useRef(false)
  const activeTurn = pending ?? turns.at(-1)
  const activePhase = activeTurn?.mode === 'comparison' ? null : pending?.phase
  const firstComparisonAnswer = activeTurn?.mode === 'comparison'
    && Object.values(activeTurn.results).some((result) => result.answer && !result.error)
  const evidence = !viewed || viewed.id === activeTurn?.id ? activeTurn : turns.find((turn) => turn.id === viewed.id)
  const evidenceMethod = evidence?.mode === 'comparison' ? viewed?.method ?? 'semantic' : null
  const benchmarkActive = Boolean(benchmarkCatalog?.active_id)

  useEffect(() => {
    const controller = new AbortController()
    let timer
    async function poll() {
      try {
        const data = await benchmarkRequest('', { signal: controller.signal })
        if (controller.signal.aborted) return
        setBenchmarkCatalog(data)
        setCatalogError('')
      } catch (failure) {
        if (!controller.signal.aborted) setCatalogError(failure.message)
      } finally {
        if (!controller.signal.aborted) timer = setTimeout(poll, 2400)
      }
    }
    poll()
    return () => {
      controller.abort()
      clearTimeout(timer)
    }
  }, [catalogVersion])

  useEffect(() => {
    const conversation = scroll.current
    if (!conversation) return
    if (activeTurn?.mode === 'comparison') {
      const turn = conversation.lastElementChild
      conversation.scrollTop += turn.getBoundingClientRect().top - conversation.getBoundingClientRect().top - 16
    } else {
      conversation.scrollTop = conversation.scrollHeight
    }
  }, [benchmarkOpen, activeTurn?.id, activeTurn?.mode, activePhase, firstComparisonAnswer])

  function showBenchmark(open) {
    history.replaceState(null, '', open ? '#benchmark' : `${location.pathname}${location.search}`)
    setBenchmarkOpen(open)
  }

  function refreshBenchmark(startedId) {
    if (startedId) setBenchmarkCatalog((data) => ({ ...data, active_id: startedId }))
    setCatalogVersion((current) => current + 1)
  }

  async function submit(value) {
    const question = value.trim()
    if (!question || inFlight.current || benchmarkActive) return
    inFlight.current = true
    const id = turns.length
    setDraft('')
    setError('')
    setViewed(null)
    setPending({ id, question, phase: 'lookup' })

    try {
      const answer = await askScripture(question, historyFor(turns), (event) => {
        setPending((turn) => turn && updatePendingTurn(turn, event))
      })
      setTurns((current) => [...current, { id, question, ...answer }])
    } catch (failure) {
      setViewed((selection) => selection?.id === id ? null : selection)
      setError(failure instanceof SyntaxError ? 'The backend returned an invalid response. Try again.' : failure.message)
      setDraft(question)
    } finally {
      inFlight.current = false
      setPending(null)
      requestAnimationFrame(() => {
        if (document.activeElement === document.body) composer.current?.focus({ preventScroll: true })
      })
    }
  }

  function clearChat() {
    setTurns([])
    setDraft('')
    setViewed(null)
    setError('')
    composer.current?.focus()
  }

  function showEvidence(id, method) {
    setViewed({ id, method })
    if (window.matchMedia('(max-width: 700px)').matches) {
      document.getElementById('evidence-title')?.focus({ preventScroll: true })
      document.getElementById('turn-evidence')?.scrollIntoView({ block: 'start' })
    }
  }

  return <div className="app-shell">
    <header className="masthead">
      <div className="brand">
        <span className="book-mark" aria-hidden="true"><i /><i /></span>
        <div><h1>Scripture Study</h1><p>Bhagavad Gita, Quran, and Bible</p></div>
      </div>
      <nav className="masthead-actions" aria-label="Study tools">
        {benchmarkOpen
          ? <button className="new-chat" onClick={() => showBenchmark(false)}>Back to chat</button>
          : <>
            <button className="new-chat" onClick={() => showBenchmark(true)}>Benchmark</button>
            <button className="new-chat" onClick={clearChat} disabled={!!pending}>
              <span aria-hidden="true">＋</span> New chat
            </button>
          </>}
      </nav>
    </header>
    {benchmarkOpen ? <Benchmark catalog={benchmarkCatalog} catalogError={catalogError}
      chatBusy={!!pending} onRunChange={refreshBenchmark} /> : <main className="workspace">
      <section className="chat" aria-label="Scripture chat">
        <div className="conversation" ref={scroll}>
          {!turns.length && !pending && <div className="welcome">
            <h2>Start with a verse.<br />Or follow a theme.</h2>
            <p>Read a passage in context, ask what it means, or compare what the scriptures say.</p>
            <div className="examples" aria-label="Example questions">
              {examples.map(({ title, query }) => <button key={title} disabled={benchmarkActive} onClick={() => submit(query)}>
                <strong>{title}</strong><span>{query}</span><i aria-hidden="true">↗</i>
              </button>)}
            </div>
          </div>}
          {(pending ? [...turns, pending] : turns).map((turn) => <Turn key={turn.id} turn={turn}
            activeId={evidence?.id} activeMethod={evidenceMethod} onEvidence={showEvidence} />)}
        </div>
        <form className="composer" onSubmit={(event) => { event.preventDefault(); submit(draft) }}>
          {error && <p className="error" role="alert">{error}</p>}
          {benchmarkActive && <p className="benchmark-chat-notice" role="status">
            Chat submissions are paused while the benchmark is running.{' '}
            <button type="button" onClick={() => showBenchmark(true)}>Open benchmark</button>
          </p>}
          <div className="composer-input">
            <label htmlFor="question" className="sr-only">Ask a question</label>
            <textarea id="question" ref={composer} placeholder="Ask about a verse or a theme…" rows={2}
              value={draft} maxLength={4000} onChange={(event) => setDraft(event.target.value)}
              onKeyDown={(event) => {
                if (event.key === 'Enter' && !event.shiftKey && !event.nativeEvent.isComposing) {
                  event.preventDefault()
                  submit(draft)
                }
              }} />
            <button className="send" type="submit" disabled={!!pending || benchmarkActive || !draft.trim()}>
              Send <span aria-hidden="true">↑</span>
            </button>
          </div>
          <span className="composer-note">
            {model && <>{model.chat_model.split('/').pop()} · {model.provider} · {model.encoder} embeddings. </>}
            {model?.provider !== 'ollama'
              ? 'Relevant chat history and passages go to the answer provider.'
              : 'Chat memory lasts for this session.'}
            {model && model.encoder !== 'snowflake' && ' Search queries go to Cloudflare.'}
          </span>
        </form>
      </section>
      <Evidence turn={evidence} method={evidenceMethod ?? 'semantic'} showingEarlier={!!evidence && evidence.id !== activeTurn?.id}
        onMethodChange={(method) => setViewed({ id: evidence.id, method })} />
    </main>}
  </div>
}

createRoot(document.getElementById('root')).render(<App />)
