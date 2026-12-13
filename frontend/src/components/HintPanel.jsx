import { HINT_LABELS } from '../packMeta'

/**
 * Hint buttons for casual games. A revealed hint turns into a chip showing its value;
 * the rest stay as buttons until the game ends.
 */
export default function HintPanel({ game, onReveal, busy }) {
  if (!game.hints_enabled) return null
  const revealed = Object.fromEntries(game.hints.map((h) => [h.type, h.value]))
  const playing = game.status === 'in_progress'
  const hidden = game.available_hints.filter((t) => !(t in revealed))
  if (!game.hints.length && !playing) return null

  return (
    <section className="hints" aria-label="Hints">
      <span className="hints-title" aria-hidden="true">💡</span>
      {game.hints.map((h) => (
        <span key={h.type} className={`hint-chip ${h.type}`}>
          <span className="hint-label">{HINT_LABELS[h.type]}</span>
          <span className="hint-value">{h.value}</span>
        </span>
      ))}
      {playing &&
        hidden.map((t) => (
          <button
            key={t}
            type="button"
            className="hint-btn"
            disabled={busy}
            onClick={(e) => {
              e.currentTarget.blur() // keep Enter for submitting guesses
              onReveal(t)
            }}
          >
            Show {HINT_LABELS[t].toLowerCase()}
          </button>
        ))}
    </section>
  )
}
