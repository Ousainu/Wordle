import { letterStates } from '../letterStates'

const ROWS = [
  ['q', 'w', 'e', 'r', 't', 'y', 'u', 'i', 'o', 'p'],
  ['a', 's', 'd', 'f', 'g', 'h', 'j', 'k', 'l'],
  ['enter', 'z', 'x', 'c', 'v', 'b', 'n', 'm', 'backspace'],
]

export default function Keyboard({ guesses, onKey, disabled }) {
  const states = letterStates(guesses)
  return (
    <div className="keyboard" aria-label="Keyboard">
      {ROWS.map((row, r) => (
        <div className="kb-row" key={r}>
          {row.map((key) => {
            const wide = key === 'enter' || key === 'backspace'
            return (
              <button
                key={key}
                type="button"
                className={`key ${wide ? 'wide' : ''} ${states[key] ?? ''}`}
                onClick={(e) => {
                  e.currentTarget.blur() // so a later physical Enter submits instead of re-pressing this key
                  onKey(key)
                }}
                disabled={disabled}
                aria-label={key === 'backspace' ? 'Delete' : key === 'enter' ? 'Enter' : `${key}${states[key] ? `, ${states[key]}` : ''}`}
              >
                {key === 'backspace' ? '⌫' : key === 'enter' ? 'Enter' : key}
              </button>
            )
          })}
        </div>
      ))}
    </div>
  )
}
