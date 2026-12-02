import { render, screen } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import App from './App.jsx'

const RESULT = {
  outcome: 'result',
  result_id: 'r1',
  dish_id: 'pad-thai',
  dish_name: 'Pad Thai',
  image: null,
  image_status: 'unavailable',
  description: { text: 'Stir-fried rice noodles.', origin: 'knowledge_base' },
  disclaimer: "This describes the typical version of this dish, not necessarily this restaurant's recipe.",
  confidence: 1,
  review_status: 'likely_match',
  review_label: 'Likely match — please review',
  sources: [{ kind: 'knowledge_base', label: 'Wikipedia — Pad thai', url: 'https://en.wikipedia.org/wiki/Pad_thai' }],
  generated_at: '2026-12-02T00:00:00Z',
  delete_after: '2026-12-03T00:00:00Z',
}

function mockResponses(...bodies) {
  const fetchMock = vi.fn()
  for (const body of bodies) {
    fetchMock.mockResolvedValueOnce({ ok: true, json: async () => body })
  }
  vi.stubGlobal('fetch', fetchMock)
  return fetchMock
}

async function lookUp(user, text) {
  await user.type(screen.getByLabelText(/dish name/i), text)
  await user.click(screen.getByRole('button', { name: /look it up|try again/i }))
}

describe('Venu flow', () => {
  beforeEach(() => vi.unstubAllGlobals())
  afterEach(() => vi.unstubAllGlobals())

  it('shows a reviewable result with label, origin, separate disclaimer, and sources', async () => {
    mockResponses(RESULT)
    const user = userEvent.setup()
    render(<App />)
    await lookUp(user, 'pad thai')

    expect(await screen.findByRole('heading', { name: 'Pad Thai' })).toBeInTheDocument()
    expect(screen.getByText('Likely match — please review')).toBeInTheDocument()
    expect(screen.getByText("From Venu's dish database")).toBeInTheDocument()
    expect(screen.getByLabelText('Disclaimer')).toHaveTextContent("not necessarily this restaurant's recipe")
    expect(screen.getByLabelText('Photo unavailable')).toBeInTheDocument()
    expect(screen.getByText('Sources (1)')).toBeInTheDocument()
  })

  it('never shows "Confirmed by you" until the diner accepts', async () => {
    mockResponses(RESULT, { outcome: 'confirmed', result_id: 'r1', review_status: 'confirmed_by_you', review_label: 'Confirmed by you' })
    const user = userEvent.setup()
    render(<App />)
    await lookUp(user, 'pad thai')
    await screen.findByRole('heading', { name: 'Pad Thai' })
    expect(screen.queryByText('Confirmed by you')).not.toBeInTheDocument()

    await user.click(screen.getByRole('button', { name: /yes, that's it/i }))
    expect(await screen.findByText('Confirmed by you')).toBeInTheDocument()
  })

  it('goes to clarification with tries left when the dish is unknown', async () => {
    mockResponses({ outcome: 'clarify', reason: 'no_match', message: "Venu didn't recognize that dish name.", retries_left: 2, best_guess: null })
    const user = userEvent.setup()
    render(<App />)
    await lookUp(user, 'moonlight dragon bowl')

    expect(await screen.findByText("Let's double-check")).toBeInTheDocument()
    expect(screen.getByText('2 tries left')).toBeInTheDocument()
    expect(screen.getByRole('button', { name: /try again/i })).toBeInTheDocument()
  })

  it('rejecting a result leads back to retry, not a dead end', async () => {
    mockResponses(RESULT, { outcome: 'clarify', reason: 'rejected', message: 'Thanks for checking.', retries_left: 2, best_guess: null })
    const user = userEvent.setup()
    render(<App />)
    await lookUp(user, 'pad thai')
    await user.click(await screen.findByRole('button', { name: /not the right dish/i }))
    expect(await screen.findByRole('button', { name: /try again/i })).toBeInTheDocument()
  })

  it('shows the ask-your-server fallback', async () => {
    mockResponses({ outcome: 'fallback', message: 'Your server can tell you exactly what is in it.' })
    const user = userEvent.setup()
    render(<App />)
    await lookUp(user, 'dragon bowl')
    expect(await screen.findByRole('heading', { name: 'Ask your server' })).toBeInTheDocument()
  })

  it('does not submit an empty dish name', () => {
    mockResponses()
    render(<App />)
    expect(screen.getByRole('button', { name: /look it up/i })).toBeDisabled()
  })
})
