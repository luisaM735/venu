// Client side of the Gateway contract (backend/app/schemas.py).
// The browser never calls an AI or image provider directly (NFR-04).

async function post(path, body) {
  const isForm = body instanceof FormData
  const res = await fetch(path, {
    method: 'POST',
    headers: isForm ? undefined : { 'Content-Type': 'application/json' },
    body: isForm ? body : JSON.stringify(body),
  })
  if (!res.ok) {
    const detail = await res.json().catch(() => ({}))
    const message = typeof detail.detail === 'string' ? detail.detail : 'Something went wrong. Please try again.'
    throw new Error(message)
  }
  return res.json()
}

export function newSessionId() {
  return crypto.randomUUID().replaceAll('-', '')
}

export function identifyText(sessionId, text, language = 'en') {
  return post('/api/identify', { session_id: sessionId, input_type: 'text', text, language })
}

export function identifyPhoto(sessionId, photoBlob, language = 'en') {
  const form = new FormData()
  form.append('session_id', sessionId)
  form.append('language', language)
  form.append('photo', photoBlob, 'menu.jpg')
  return post('/api/identify-photo', form)
}

export function sendFeedback(sessionId, resultId, verdict) {
  return post('/api/feedback', { session_id: sessionId, result_id: resultId, verdict })
}
