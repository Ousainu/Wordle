import { useEffect, useState } from 'react'

const STORAGE_KEY = 'wordle.theme'
const HINT_KEY = 'wordle.themeHintSeen'
const HINT_MS = 8000

function hintSeen() {
  try {
    return localStorage.getItem(HINT_KEY) === '1'
  } catch {
    return true // can't remember dismissal, so don't nag on every visit
  }
}

function savedTheme() {
  try {
    return localStorage.getItem(STORAGE_KEY) === 'light' ? 'light' : 'dark'
  } catch {
    return 'dark'
  }
}

const Sun = () => (
  <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" aria-hidden="true">
    <circle cx="12" cy="12" r="4" />
    <path d="M12 2v2M12 20v2M4.93 4.93l1.41 1.41M17.66 17.66l1.41 1.41M2 12h2M20 12h2M4.93 19.07l1.41-1.41M17.66 6.34l1.41-1.41" />
  </svg>
)

const Moon = () => (
  <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true">
    <path d="M21 12.79A9 9 0 1 1 11.21 3 7 7 0 0 0 21 12.79z" />
  </svg>
)

/** Dark by default; the choice is saved and applied as data-theme on <html>. */
export default function ThemeToggle() {
  const [theme, setTheme] = useState(savedTheme)
  const [showHint, setShowHint] = useState(() => !hintSeen())

  const dismissHint = () => {
    setShowHint(false)
    try {
      localStorage.setItem(HINT_KEY, '1')
    } catch {
      /* ignore */
    }
  }

  // The first-launch hint goes away by itself after a few seconds.
  useEffect(() => {
    if (!showHint) return
    const t = setTimeout(dismissHint, HINT_MS)
    return () => clearTimeout(t)
  }, [showHint])

  useEffect(() => {
    const root = document.documentElement
    if (theme === 'light') root.dataset.theme = 'light'
    else delete root.dataset.theme
    try {
      localStorage.setItem(STORAGE_KEY, theme)
    } catch {
      /* private mode etc.: the theme still applies for this visit */
    }
  }, [theme])

  const next = theme === 'dark' ? 'light' : 'dark'
  return (
    <div className="theme-toggle-wrap">
      <button
        type="button"
        className="theme-toggle"
        onClick={(e) => {
          e.currentTarget.blur() // keep Enter for submitting guesses
          setTheme(next)
          dismissHint()
        }}
        aria-label={`Switch to ${next} mode`}
        title={`Switch to ${next} mode`}
      >
        {theme === 'dark' ? <Sun /> : <Moon />}
      </button>
      {showHint && (
        <div className="theme-hint" role="status">
          <span>Prefer {next}? Switch between light and dark mode here.</span>
          <button
            type="button"
            className="theme-hint-close"
            onClick={(e) => {
              e.currentTarget.blur()
              dismissHint()
            }}
          >
            Got it
          </button>
        </div>
      )}
    </div>
  )
}
