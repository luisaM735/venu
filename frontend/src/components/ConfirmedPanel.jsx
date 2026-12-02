import ReviewBadge from './ReviewBadge.jsx'

export default function ConfirmedPanel({ result, confirmed, onStartOver }) {
  return (
    <section className="card confirmed" role="status">
      <ReviewBadge status={confirmed.review_status} label={confirmed.review_label} />
      <h2>{result?.dish_name}</h2>
      <p>Enjoy your meal! For allergies or dietary needs, check with your server.</p>
      <button className="btn primary" onClick={onStartOver}>
        Look up another dish
      </button>
    </section>
  )
}
