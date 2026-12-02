import DishInput from './DishInput.jsx'
import ReviewBadge from './ReviewBadge.jsx'

// FR-06: retry / rephrase / type, without restarting the whole flow.
export default function ClarifyPanel({ clarify, onSubmit, onGiveUp, loading }) {
  const tries = clarify.retries_left === 1 ? '1 try left' : `${clarify.retries_left} tries left`

  return (
    <section className="clarify">
      <div className="card notice">
        <h2>Let's double-check</h2>
        <p>{clarify.message}</p>
        {clarify.best_guess && (
          <p className="best-guess">
            <ReviewBadge status="best_guess" label={clarify.review_label} />{' '}
            {clarify.best_guess.dish_name} ({Math.round(clarify.best_guess.confidence * 100)}%)
          </p>
        )}
        <p className="tries">{tries}</p>
      </div>
      <DishInput
        key={clarify.retries_left}
        onSubmit={onSubmit}
        loading={loading}
        label="Type the dish name again"
        buttonText="Try again"
      />
      <button className="btn link" onClick={onGiveUp}>
        Start a new lookup
      </button>
    </section>
  )
}
