import { useState } from 'react'
import { identifyPhoto, identifyText, newSessionId, sendFeedback } from './api.js'
import { preparePhoto } from './photo.js'
import DishInput from './components/DishInput.jsx'
import ResultCard from './components/ResultCard.jsx'
import ClarifyPanel from './components/ClarifyPanel.jsx'
import FallbackPanel from './components/FallbackPanel.jsx'
import ConfirmedPanel from './components/ConfirmedPanel.jsx'
import LanguagePicker from './components/LanguagePicker.jsx'
import { initialLanguage, saveLanguage } from './languages.js'

// Screens follow the backend `outcome` field:
// input → result | clarify | fallback; result → confirmed | clarify | fallback
export default function App() {
  const [sessionId, setSessionId] = useState(newSessionId)
  const [response, setResponse] = useState(null)
  const [lastResult, setLastResult] = useState(null)
  const [loading, setLoading] = useState(false)
  const [loadingText, setLoadingText] = useState('')
  const [error, setError] = useState(null)
  const [language, setLanguage] = useState(initialLanguage)

  function changeLanguage(code) {
    setLanguage(code)
    saveLanguage(code)
  }

  async function run(action, message = 'Looking it up…') {
    setLoading(true)
    setLoadingText(message)
    setError(null)
    try {
      const body = await action()
      if (body.outcome === 'result') setLastResult(body)
      setResponse(body)
    } catch (e) {
      setError(e.message)
    } finally {
      setLoading(false)
    }
  }

  const lookUp = (text) => run(() => identifyText(sessionId, text, language))
  const lookUpPhoto = (file) =>
    run(async () => {
      const photo = await preparePhoto(file) // throws a friendly error before any upload
      return identifyPhoto(sessionId, photo, language)
    }, 'Reading your photo…')
  const accept = () => run(() => sendFeedback(sessionId, lastResult.result_id, 'accept'))
  const reject = () => run(() => sendFeedback(sessionId, lastResult.result_id, 'reject'))

  function startOver() {
    setSessionId(newSessionId())
    setResponse(null)
    setLastResult(null)
    setError(null)
  }

  const outcome = response?.outcome

  return (
    <div className="app">
      <header className="app-header">
        <h1>Venu</h1>
        <p className="tagline">Know what you're ordering.</p>
        <LanguagePicker value={language} onChange={changeLanguage} disabled={loading} />
      </header>

      <main>
        {!response && <DishInput onSubmit={lookUp} onPhoto={lookUpPhoto} loading={loading} />}

        {outcome === 'result' && (
          <ResultCard result={response} language={language} onAccept={accept} onReject={reject} loading={loading} />
        )}

        {outcome === 'clarify' && (
          <ClarifyPanel clarify={response} onSubmit={lookUp} onPhoto={lookUpPhoto} onGiveUp={startOver} loading={loading} />
        )}

        {loading && (
          <p className="loading" role="status">
            {loadingText}
          </p>
        )}

        {outcome === 'fallback' && <FallbackPanel message={response.message} onStartOver={startOver} />}

        {outcome === 'confirmed' && (
          <ConfirmedPanel result={lastResult} confirmed={response} onStartOver={startOver} />
        )}

        {error && (
          <p className="error" role="alert">
            {error}
          </p>
        )}
      </main>

      <footer className="app-footer">
        Venu only gives advice. It never orders for you.
      </footer>
    </div>
  )
}
