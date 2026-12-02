// NFR-06: visible review-status label. Text comes from the backend so the
// wording is defined in one place.
export default function ReviewBadge({ status, label }) {
  return <span className={`badge badge-${status}`}>{label}</span>
}
