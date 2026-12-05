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

  it('uploads a photo and shows what Venu read from it', async () => {
    const fetchMock = mockResponses({
      ...RESULT,
      read_from_photo: { text: 'Phat Thai', legibility: 'clear', script: 'printed_latin', language: 'en' },
    })
    const user = userEvent.setup()
    render(<App />)
    const photo = new File(['fake-jpeg-bytes'], 'menu.jpg', { type: 'image/jpeg' })
    await user.upload(screen.getByTestId('photo-input'), photo)

    expect(await screen.findByRole('heading', { name: 'Pad Thai' })).toBeInTheDocument()
    expect(screen.getByText('“Phat Thai”')).toBeInTheDocument()
    const [url, options] = fetchMock.mock.calls[0]
    expect(url).toBe('/api/identify-photo')
    expect(options.body).toBeInstanceOf(FormData)
    expect(options.body.get('photo')).toBeTruthy()
  })

  it('rejects a non-image file on the phone without uploading it', async () => {
    const fetchMock = mockResponses()
    const user = userEvent.setup({ applyAccept: false })
    render(<App />)
    const notPhoto = new File(['%PDF'], 'menu.pdf', { type: 'application/pdf' })
    await user.upload(screen.getByTestId('photo-input'), notPhoto)

    expect(await screen.findByRole('alert')).toHaveTextContent("isn't a photo")
    expect(fetchMock).not.toHaveBeenCalled()
  })

  it('offers to retake the photo when it was unreadable', async () => {
    mockResponses({
      outcome: 'clarify',
      reason: 'unreadable_photo',
      message: "Venu couldn't read a dish name in that photo.",
      retries_left: 2,
      best_guess: null,
      read_from_photo: { text: '', legibility: 'illegible', script: 'none', language: 'unknown' },
    })
    const user = userEvent.setup()
    render(<App />)
    await user.upload(screen.getByTestId('photo-input'), new File(['x'], 'blurry.jpg', { type: 'image/jpeg' }))

    expect(await screen.findByRole('button', { name: /retake photo/i })).toBeInTheDocument()
    expect(screen.getByText(/couldn't find a dish name/i)).toBeInTheDocument()
  })

  it('shows a friendly message when the reading service is down', async () => {
    vi.stubGlobal(
      'fetch',
      vi.fn().mockResolvedValue({
        ok: false,
        json: async () => ({ detail: "Venu couldn't read the photo right now. Type the dish name instead." }),
      }),
    )
    const user = userEvent.setup()
    render(<App />)
    await user.upload(screen.getByTestId('photo-input'), new File(['x'], 'menu.jpg', { type: 'image/jpeg' }))
    expect(await screen.findByRole('alert')).toHaveTextContent('Type the dish name instead')
    expect(screen.getByLabelText(/dish name/i)).toBeInTheDocument() // can still type
  })

  it('shows the dish photo with its author, license, and source', async () => {
    const user = userEvent.setup()
    mockResponses({
      ...RESULT,
      image_status: 'available',
      image: {
        url: 'https://upload.wikimedia.org/960px-Phat_Thai.jpg',
        provider: 'Wikimedia Commons',
        license: 'CC BY-SA 3.0',
        license_url: 'https://creativecommons.org/licenses/by-sa/3.0',
        author: 'Takeaway',
        source_page: 'https://commons.wikimedia.org/wiki/File:Phat_Thai.jpg',
      },
    })
    render(<App />)
    await lookUp(user, 'Pad Thai')

    const img = await screen.findByRole('img', { name: /typical pad thai/i })
    expect(img).toHaveAttribute('src', 'https://upload.wikimedia.org/960px-Phat_Thai.jpg')
    expect(screen.getByRole('link', { name: 'Takeaway' })).toHaveAttribute(
      'href',
      'https://commons.wikimedia.org/wiki/File:Phat_Thai.jpg',
    )
    expect(screen.getByRole('link', { name: 'CC BY-SA 3.0' })).toBeInTheDocument()
    expect(screen.getByText(/not this restaurant's dish/i)).toBeInTheDocument()
  })

  it('falls back to "Photo unavailable" if the photo fails to load', async () => {
    const user = userEvent.setup()
    mockResponses({
      ...RESULT,
      image_status: 'available',
      image: { url: 'https://x/broken.jpg', provider: 'Wikimedia Commons', license: 'CC0', author: 'A', source_page: 'https://x' },
    })
    render(<App />)
    await lookUp(user, 'Pad Thai')

    const img = await screen.findByRole('img', { name: /typical pad thai/i })
    img.dispatchEvent(new Event('error'))
    expect(await screen.findByRole('img', { name: /photo unavailable/i })).toBeInTheDocument()
    expect(screen.getByText(/stir-fried rice noodles/i)).toBeInTheDocument()
  })

  it('labels an AI-written description and keeps the disclaimer separate', async () => {
    const user = userEvent.setup()
    mockResponses({
      ...RESULT,
      description: { text: 'Rice noodles fried with egg and peanuts.', origin: 'ai_generated', language: 'en', reading_grade: 4.1 },
    })
    render(<App />)
    await lookUp(user, 'Pad Thai')

    expect(await screen.findByText('AI-generated description')).toBeInTheDocument()
    const description = screen.getByText('Rice noodles fried with egg and peanuts.')
    const disclaimer = screen.getByLabelText('Disclaimer')
    expect(disclaimer).not.toContainElement(description)
    expect(screen.queryByText(/couldn't write it/i)).not.toBeInTheDocument()
  })

  it('says when the description could not be written in the diner\'s language', async () => {
    const user = userEvent.setup()
    localStorage.setItem('venu-language', 'es')
    mockResponses(RESULT) // stored English description: AI was unavailable
    render(<App />)
    await lookUp(user, 'Pad Thai')

    expect(await screen.findByText(/shown in english: venu couldn't write it in/i)).toBeInTheDocument()
    expect(screen.getByText("From Venu's dish database")).toBeInTheDocument()
    localStorage.removeItem('venu-language')
  })

  it('does not submit an empty dish name', () => {
    mockResponses()
    render(<App />)
    expect(screen.getByRole('button', { name: /look it up/i })).toBeDisabled()
  })
})

describe('Translation (FR-03)', () => {
  beforeEach(() => {
    vi.unstubAllGlobals()
    localStorage.clear()
  })
  afterEach(() => vi.unstubAllGlobals())

  const translated = (over = {}) => ({
    ...RESULT,
    dish_name: 'Pappardelle al cinghiale',
    translation: {
      original: 'Pappardelle al ragù di cinghiale',
      source_language: 'it',
      target_language: 'en',
      translated_text: 'Pappardelle with wild boar ragù',
      quality: 'high',
      status: 'translated',
      ...over,
    },
  })

  it('shows what the menu name means, labeled as an AI translation', async () => {
    mockResponses(translated())
    const user = userEvent.setup()
    render(<App />)
    await lookUp(user, 'Pappardelle al ragù di cinghiale')
    expect(await screen.findByText(/Italian on the menu/)).toBeInTheDocument()
    expect(screen.getByText('“Pappardelle with wild boar ragù”')).toBeInTheDocument()
    expect(screen.getByText('AI translation')).toBeInTheDocument()
  })

  it('warns when the translation may be inexact', async () => {
    mockResponses(translated({ quality: 'medium' }))
    const user = userEvent.setup()
    render(<App />)
    await lookUp(user, 'x')
    expect(await screen.findByText('AI translation, may be inexact')).toBeInTheDocument()
  })

  it('says so when no translation could be made', async () => {
    mockResponses(translated({ status: 'unavailable', translated_text: 'Pappardelle al ragù di cinghiale', quality: null }))
    const user = userEvent.setup()
    render(<App />)
    await lookUp(user, 'x')
    expect(await screen.findByText(/couldn't translate the menu name/)).toBeInTheDocument()
  })

  it("sends the diner's chosen language and remembers it", async () => {
    const fetchMock = mockResponses(RESULT)
    const user = userEvent.setup()
    render(<App />)
    await user.selectOptions(screen.getByLabelText('Your language'), 'es')
    await lookUp(user, 'pad thai')
    await screen.findByRole('heading', { name: 'Pad Thai' })
    expect(JSON.parse(fetchMock.mock.calls[0][1].body).language).toBe('es')
    expect(localStorage.getItem('venu-language')).toBe('es')
  })
})
