import { useState } from 'react'

export default function DishInput({ onSubmit, loading, label = 'Type a dish name from the menu', buttonText = 'Look it up' }) {
  const [text, setText] = useState('')
  const trimmed = text.trim()

  function handleSubmit(e) {
    e.preventDefault()
    if (trimmed) onSubmit(trimmed)
  }

  return (
    <form className="dish-input card" onSubmit={handleSubmit}>
      <label htmlFor="dish-name">{label}</label>
      <input
        id="dish-name"
        type="text"
        value={text}
        onChange={(e) => setText(e.target.value)}
        placeholder="e.g. Shakshuka"
        maxLength={120}
        autoComplete="off"
        autoCapitalize="words"
      />
      <button type="submit" className="btn primary" disabled={!trimmed || loading}>
        {loading ? 'Looking…' : buttonText}
      </button>
      <p className="hint">Photo input is coming soon.</p>
    </form>
  )
}
