import DishPhoto from './DishPhoto.jsx'
import PhotoReading from './PhotoReading.jsx'
import ReviewBadge from './ReviewBadge.jsx'
import TranslationNote from './TranslationNote.jsx'
import { languageName } from '../languages.js'

const ORIGIN_LABELS = {
  knowledge_base: "From Venu's dish database",
  ai_generated: 'AI-generated description',
}

// FR-09: image and description together on one screen.
export default function ResultCard({ result, language = 'en', onAccept, onReject, loading }) {
  const percent = Math.round(result.confidence * 100)
  const descLanguage = result.description.language || 'en'
  // AI couldn't write it in the diner's language, so the stored English text is shown (A2 §7.4)
  const notInYourLanguage = descLanguage !== language

  return (
    <article className="card result" aria-labelledby="dish-title">
      <ReviewBadge status={result.review_status} label={result.review_label} />
      <h2 id="dish-title">{result.dish_name}</h2>
      <p className="confidence">Match confidence: {percent}%</p>
      <PhotoReading reading={result.read_from_photo} />
      <TranslationNote translation={result.translation} />

      <DishPhoto image={result.image_status === 'available' ? result.image : null} dishName={result.dish_name} />

      {/* NFR-10: the origin of the description is always shown */}
      <section className="description">
        <span className={`origin origin-${result.description.origin}`}>
          {ORIGIN_LABELS[result.description.origin]}
        </span>
        <p lang={descLanguage}>{result.description.text}</p>
        {notInYourLanguage && (
          <p className="description-note">
            Shown in {languageName(descLanguage)}: Venu couldn't write it in {languageName(language)} right now.
          </p>
        )}
      </section>

      {/* NFR-13: disclaimer is a separate block, never merged into the description */}
      <aside className="disclaimer" aria-label="Disclaimer">
        {result.disclaimer}
      </aside>

      {/* NFR-05: source references, viewable on request */}
      <details className="sources">
        <summary>Sources ({result.sources.length})</summary>
        <ul>
          {result.sources.map((s, i) => (
            <li key={i}>
              {s.url ? (
                <a href={s.url} target="_blank" rel="noreferrer">
                  {s.label}
                </a>
              ) : (
                s.label
              )}
            </li>
          ))}
        </ul>
      </details>

      {/* FR-10 / NFR-12: diner decides; nothing is forced */}
      <div className="actions">
        <button className="btn primary" onClick={onAccept} disabled={loading}>
          Yes, that's it
        </button>
        <button className="btn secondary" onClick={onReject} disabled={loading}>
          Not the right dish
        </button>
      </div>
    </article>
  )
}
