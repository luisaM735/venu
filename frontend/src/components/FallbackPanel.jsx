// FR-11: say so clearly instead of guessing.
export default function FallbackPanel({ message, onStartOver }) {
  return (
    <section className="card fallback" role="status">
      <h2>Ask your server</h2>
      <p>{message}</p>
      <button className="btn primary" onClick={onStartOver}>
        Look up another dish
      </button>
    </section>
  )
}
