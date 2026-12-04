// The diner's language (FR-03). The menu name is translated into this language.
// The app's own buttons and labels stay in English for now.
export const LANGUAGES = [
  { code: 'en', label: 'English' },
  { code: 'es', label: 'Español' },
  { code: 'fr', label: 'Français' },
  { code: 'pt', label: 'Português' },
  { code: 'de', label: 'Deutsch' },
  { code: 'zh', label: '中文' },
  { code: 'ko', label: '한국어' },
  { code: 'ja', label: '日本語' },
]

const STORAGE_KEY = 'venu-language'
const supported = (code) => LANGUAGES.some((l) => l.code === code)

export function initialLanguage() {
  try {
    const saved = localStorage.getItem(STORAGE_KEY)
    if (supported(saved)) return saved
  } catch {
    // storage blocked (private mode) — fall through
  }
  const fromBrowser = (navigator.language || 'en').split('-')[0]
  return supported(fromBrowser) ? fromBrowser : 'en'
}

export function saveLanguage(code) {
  try {
    localStorage.setItem(STORAGE_KEY, code)
  } catch {
    // not saved; the choice still applies for this visit
  }
}

// "it" → "Italian". Falls back to the code if the browser can't name it.
export function languageName(code) {
  if (!code || code === 'unknown') return 'another language'
  try {
    return new Intl.DisplayNames(['en'], { type: 'language' }).of(code) || code
  } catch {
    return code
  }
}
