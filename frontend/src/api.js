export async function askScripture(question, history, onEvent) {
  let response
  try {
    response = await fetch('/api/chat', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ question, history }),
    })
  } catch {
    throw new Error('Start the local Python backend, then try again.')
  }

  if (!response.ok || !response.body) {
    if (response.status === 409) {
      const { detail } = await response.json().catch(() => ({}))
      throw new Error(typeof detail === 'string' ? detail : 'Chat will resume when the benchmark stops.')
    }
    throw new Error(response.status === 422
      ? 'Check the question length and try again.'
      : 'The local backend is unavailable. Start it, then try again.')
  }

  const reader = response.body.getReader()
  const decoder = new TextDecoder()
  let pending = ''
  let answer
  try {
    while (true) {
      const { value, done } = await reader.read()
      pending += decoder.decode(value, { stream: !done })
      const lines = pending.split('\n')
      pending = lines.pop()
      if (done && pending.trim()) lines.push(pending)
      for (const line of lines) {
        if (!line.trim()) continue
        const event = JSON.parse(line)
        if (event.type === 'error') throw new Error(event.message)
        if (event.type === 'answer') answer = event
        else onEvent(event)
      }
      if (done) {
        if (answer) return answer
        throw new Error('The backend stopped before sending an answer. Try again.')
      }
    }
  } finally {
    await reader.cancel().catch(() => {})
    reader.releaseLock()
  }
}

export async function benchmarkRequest(path = '', { body, ...options } = {}) {
  const response = await fetch(`/api/evals${path}`, {
    ...options,
    ...(body === undefined ? {} : {
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(body),
    }),
  })
  const result = await response.json().catch(() => null)
  if (!response.ok || !result) {
    throw new Error(typeof result?.detail === 'string' ? result.detail : 'Could not reach the benchmark. Check the local backend and try again.')
  }
  return result
}
