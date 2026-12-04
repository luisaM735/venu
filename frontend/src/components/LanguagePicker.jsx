import { LANGUAGES } from '../languages.js'

export default function LanguagePicker({ value, onChange, disabled }) {
  return (
    <label className="language-picker">
      <span>Your language</span>
      <select value={value} onChange={(e) => onChange(e.target.value)} disabled={disabled}>
        {LANGUAGES.map((l) => (
          <option key={l.code} value={l.code}>
            {l.label}
          </option>
        ))}
      </select>
    </label>
  )
}
