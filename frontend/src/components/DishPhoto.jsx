import { useState } from 'react'

// FR-07 / FR-09: the dish photo sits above the description, credited as its license
// requires (author, license, link to the source page). If the photo can't load on the
// phone, it falls back to the same "Photo unavailable" box as a provider outage (A2 §7.4).
export default function DishPhoto({ image, dishName }) {
  const [failed, setFailed] = useState(false)

  if (!image || failed) {
    return (
      <div className="dish-photo placeholder" role="img" aria-label="Photo unavailable">
        Photo unavailable
      </div>
    )
  }

  return (
    <figure className="dish-photo">
      <img
        src={image.url}
        alt={`A typical ${dishName}`}
        loading="lazy"
        referrerPolicy="no-referrer"
        onError={() => setFailed(true)}
      />
      <figcaption>
        Typical example, not this restaurant's dish. Photo:{' '}
        <a href={image.source_page} target="_blank" rel="noreferrer">
          {image.author}
        </a>
        ,{' '}
        {image.license_url ? (
          <a href={image.license_url} target="_blank" rel="noreferrer">
            {image.license}
          </a>
        ) : (
          image.license
        )}
        , via {image.provider}
      </figcaption>
    </figure>
  )
}
