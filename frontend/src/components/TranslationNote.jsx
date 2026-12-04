import { languageName } from '../languages.js'

// FR-03: what the menu name means in the diner's language. Always labeled as an
// AI translation (NFR-10); when it couldn't be made, says so instead (§7.4).
export default function TranslationNote({ translation }) {
  if (!translation || translation.status === 'same_language') return null

  if (translation.status === 'unavailable') {
    return (
      <p className="translation unavailable">
        🌐 Venu couldn't translate the menu name right now, so it's shown as written.
      </p>
    )
  }

  const unsure = translation.quality === 'medium' || translation.quality === 'low'
  return (
    <p className="translation">
      🌐 {languageName(translation.source_language)} on the menu: “{translation.original}” means{' '}
      <strong>“{translation.translated_text}”</strong>{' '}
      <span className="origin origin-ai_generated">AI translation{unsure ? ', may be inexact' : ''}</span>
    </p>
  )
}
