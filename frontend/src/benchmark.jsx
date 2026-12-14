import { useEffect, useState } from 'react'
import { benchmarkRequest } from './api'
import { BenchmarkSummary, CaseResult, RunSettings } from './benchmark-results'
import './benchmark.css'

const activeStatuses = ['queued', 'running', 'stopping']
const statusNames = {
  queued: 'Queued', running: 'Running', stopping: 'Stopping after current case', paused: 'Paused',
  completed: 'Completed', completed_with_errors: 'Completed with errors', failed: 'Failed',
  pending: 'Pending', passed: 'Passed',
}
const statusLabel = (status) => statusNames[status] ?? status
const selectionKey = 'scripture-benchmark-run'

function CaseList({ title, cases, selected, onSelect }) {
  return <section className="benchmark-case-list">
    <h3>{title} <span>{cases.length}</span></h3>
    <ul>
      {cases.map((item) => <li key={item.id}>
        <button type="button" aria-current={item.id === selected ? 'true' : undefined} onClick={() => onSelect(item.id)}>
          <span>{item.question}</span>
          <small data-status={item.status}>{statusLabel(item.status)}</small>
        </button>
      </li>)}
    </ul>
  </section>
}

export function Benchmark({ catalog, catalogError, chatBusy, onRunChange }) {
  const [selection, setSelection] = useState(() => sessionStorage.getItem(selectionKey))
  const [caseSelection, setCaseSelection] = useState(null)
  const [run, setRun] = useState(null)
  const [detail, setDetail] = useState(null)
  const [runError, setRunError] = useState('')
  const [caseError, setCaseError] = useState('')
  const [actionError, setActionError] = useState('')
  const [action, setAction] = useState('')
  const [revision, setRevision] = useState(0)
  const [caseRevision, setCaseRevision] = useState(0)
  const runs = catalog?.runs ?? []
  const activeId = catalog?.active_id
  const runId = runs.find((item) => item.id === selection)?.id ?? activeId ?? runs[0]?.id
  const current = run?.id === runId ? run : null
  const cases = current?.cases ?? []
  const selected = cases.find((item) => item.id === caseSelection) ?? cases[0]
  const caseId = selected?.id
  const caseStatus = selected?.status
  const caseDetail = detail && detail.runId === runId && detail.id === caseId && detail.status === caseStatus
    ? detail.data : null
  const selectedActive = Boolean(activeId && activeId === runId)
  const runPath = runId ? `/${encodeURIComponent(runId)}` : ''
  const casePath = caseId ? `${runPath}/cases/${encodeURIComponent(caseId)}` : ''

  useEffect(() => {
    setRunError('')
    if (!runId) return
    const controller = new AbortController()
    let timer
    async function load() {
      let retry = selectedActive
      try {
        const data = await benchmarkRequest(runPath, { signal: controller.signal })
        if (controller.signal.aborted) return
        setRun(data)
        setRunError('')
        retry = activeStatuses.includes(data.status)
      } catch (failure) {
        if (!controller.signal.aborted) setRunError(failure.message)
      } finally {
        if (retry && !controller.signal.aborted) timer = setTimeout(load, 1400)
      }
    }
    load()
    return () => {
      controller.abort()
      clearTimeout(timer)
    }
  }, [runId, runPath, revision, selectedActive])

  useEffect(() => {
    setCaseError('')
    if (!caseId) return
    const controller = new AbortController()
    benchmarkRequest(casePath, { signal: controller.signal }).then((data) => {
      if (!controller.signal.aborted) setDetail({ runId, id: caseId, status: caseStatus, data })
    }).catch((failure) => {
      if (!controller.signal.aborted) setCaseError(failure.message)
    })
    return () => controller.abort()
  }, [runId, caseId, casePath, caseStatus, caseRevision])

  function selectRun(id) {
    sessionStorage.setItem(selectionKey, id)
    setSelection(id)
    setCaseSelection(null)
    setActionError('')
  }

  async function changeRun(kind) {
    setAction(kind)
    setActionError('')
    try {
      const stopping = kind === 'stop'
      const data = await benchmarkRequest(stopping ? `${runPath}/stop` : '', {
        method: 'POST',
        body: stopping ? undefined : kind === 'resume' ? { resume_id: runId } : {},
      })
      if (kind === 'new') selectRun(data.id)
      if (stopping) setRun((value) => value?.id === runId ? { ...value, status: 'stopping' } : value)
      onRunChange(stopping ? null : data.id)
      setRevision((value) => value + 1)
    } catch (failure) {
      setActionError(failure.message)
      onRunChange()
    } finally {
      setAction('')
    }
  }

  async function saveReview(method, answer_sha256, scores) {
    const data = await benchmarkRequest(casePath, { method: 'PUT', body: { method, answer_sha256, scores } })
    setDetail((value) => value?.runId === runId && value.id === caseId
      ? { ...value, data: { ...value.data, reviews: { ...value.data.reviews, [method]: data.reviews[method] } } }
      : value)
    setRevision((value) => value + 1)
  }

  const total = current?.cases.length ?? catalog?.suite_count ?? 31
  const finished = current?.summary?.cases_attempted
    ?? cases.filter((item) => !['pending', 'running', 'queued'].includes(item.status)).length
  const currentCaseId = typeof current?.current_case === 'string' ? current.current_case : current?.current_case?.id
  const currentQuestion = currentCaseId === 'warmup' ? 'Warming up the retrieval and answer models…'
    : cases.find((item) => item.id === currentCaseId)?.question ?? current?.current_case?.question
  const runStatus = current?.status ?? runs.find((item) => item.id === runId)?.status
  const canStop = runId && selectedActive && ['queued', 'running'].includes(runStatus)
  const canResume = current && !current.readonly && ['paused', 'failed', 'completed_with_errors'].includes(runStatus)
  const blocked = Boolean(activeId || chatBusy || action)

  return <main className="benchmark" aria-labelledby="benchmark-title">
    <header className="benchmark-header">
      <div><h2 id="benchmark-title">Benchmark</h2>
        <p>Compare Semantic and Hybrid answers, evidence, and timing.</p>
      </div>
      <div className="benchmark-actions">
        {canStop && <button className="new-chat" disabled={!!action} onClick={() => changeRun('stop')}>Stop after current case</button>}
        {canResume && <button className="new-chat" disabled={blocked} onClick={() => changeRun('resume')}>Resume run</button>}
        <button className="benchmark-primary" disabled={blocked || !catalog} onClick={() => changeRun('new')}>
          {action === 'new' ? 'Starting…' : `Run all ${catalog?.suite_count ?? 31} cases`}
        </button>
      </div>
    </header>
    {chatBusy && <p className="benchmark-message" role="status">Wait for the current chat answer before starting a run.</p>}
    {catalogError && <p className="error" role="alert">{catalogError}</p>}
    {actionError && <p className="error" role="alert">{actionError}</p>}
    <div className="benchmark-run-bar">
      {runs.length > 0 && <label>Benchmark run
        <select value={runId ?? ''} onChange={(event) => selectRun(event.target.value)}>
          {runs.map((item) => <option key={item.id} value={item.id}>
            {item.label ?? item.id}{item.id === activeId ? ' (active)' : item.readonly ? ' (archived)' : ''}
          </option>)}
        </select>
      </label>}
      {activeId && !selectedActive && <button className="new-chat" onClick={() => selectRun(activeId)}>View active run</button>}
      {current && <div className="benchmark-progress" role="status">
        <div><strong>{statusLabel(runStatus)}</strong><span>{finished} of {total} cases attempted</span></div>
        <progress aria-label="Benchmark cases attempted" max={total} value={finished} />
        {currentQuestion && <p>{currentQuestion}</p>}
        {current.readonly && <p>Archived run · Read-only</p>}
      </div>}
    </div>
    {runError && <p className="error" role="alert">{runError} <button type="button" onClick={() => setRevision((value) => value + 1)}>Retry</button></p>}
    {current?.error && <p className="error" role="alert">{current.error}</p>}
    {!runId && !catalogError && <p className="benchmark-message" role="status">
      {catalog ? 'Run the suite to see benchmark results here.' : 'Loading benchmark runs…'}
    </p>}
    {runId && !current && !runError && <p className="benchmark-message" role="status">Loading run…</p>}
    {current && <>
      <BenchmarkSummary summary={current.summary} manual={current.manual} />
      <RunSettings settings={current.settings} readonly={current.readonly} />
      <div className="benchmark-workspace">
        <nav className="benchmark-cases" aria-label="Benchmark cases">
          <CaseList title="Comparison questions" cases={cases.filter((item) => item.category !== 'exact')}
            selected={caseId} onSelect={setCaseSelection} />
          <CaseList title="Exact-reference checks" cases={cases.filter((item) => item.category === 'exact')}
            selected={caseId} onSelect={setCaseSelection} />
        </nav>
        <section className="benchmark-case" aria-label="Selected case">
          {selected && <>
            <header className="benchmark-case-header">
              <p>{selected.category === 'exact' ? 'Exact-reference check' : selected.category}</p>
              <h3>{selected.question}</h3>
            </header>
            {caseError && <p className="error" role="alert">{caseError} <button type="button"
              onClick={() => setCaseRevision((value) => value + 1)}>Retry</button></p>}
            {!caseDetail && !caseError && <p className="benchmark-message" role="status">Loading case…</p>}
            {caseDetail && <CaseResult key={`${runId}/${caseId}`} detail={caseDetail} status={statusLabel(caseStatus)}
              readonly={current.readonly} rubric={current.rubric} onSave={saveReview} />}
          </>}
        </section>
      </div>
    </>}
  </main>
}
