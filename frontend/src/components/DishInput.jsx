import { useRef, useState } from 'react'

export default function DishInput({
  onSubmit,
  onPhoto,
  loading,
  label = 'Type a dish name from the menu',
  buttonText = 'Look it up',
  photoText = 'Take or choose a photo',
}) {
  const [text, setText] = useState('')
  const fileRef = useRef(null)
  const trimmed = text.trim()

  function handleSubmit(e) {
    e.preventDefault()
    if (trimmed) onSubmit(trimmed)
  }

  function handleFile(e) {
    const file = e.target.files?.[0]
    e.target.value = '' // lets the diner pick the same file again
    if (file) onPhoto(file)
  }

  return (
    <div className="dish-input card">
      {onPhoto && (
        <>
          <button type="button" className="btn primary photo-btn" onClick={() => fileRef.current?.click()} disabled={loading}>
            📷 {photoText}
          </button>
          <input
            ref={fileRef}
            type="file"
            accept="image/*"
            capture="environment"
            onChange={handleFile}
            hidden
            data-testid="photo-input"
          />
          <div className="divider">
            <span>or</span>
          </div>
        </>
      )}
      <form onSubmit={handleSubmit}>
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
        <button type="submit" className={`btn ${onPhoto ? 'secondary' : 'primary'}`} disabled={!trimmed || loading}>
          {buttonText}
        </button>
      </form>
    </div>
  )
}
