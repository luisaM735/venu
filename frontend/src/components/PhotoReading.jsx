const LEGIBILITY = {
  clear: 'clearly',
  partly_legible: 'partly',
  illegible: "couldn't clearly",
}

// Shows what Venu read from the photo, so the diner can catch a misreading.
export default function PhotoReading({ reading }) {
  if (!reading) return null
  if (!reading.text) {
    return <p className="photo-reading">📷 Venu couldn't find a dish name in your photo.</p>
  }
  return (
    <p className="photo-reading">
      📷 From your photo, Venu {LEGIBILITY[reading.legibility]} read: <strong>“{reading.text}”</strong>
    </p>
  )
}
