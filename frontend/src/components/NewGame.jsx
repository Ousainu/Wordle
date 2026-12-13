import { HINT_LABELS, PACK_ICONS } from '../packMeta'

const LENGTHS = [5, 6, 7, 8]

/**
 * Settings for the next game: word pack, word length, and whether hints are on.
 * `settings` is { pack, length, hints }; `onChange` receives the fields that changed.
 */
export default function NewGame({ packs, settings, onChange, onStart, busy, compact = false }) {
  const pack = packs.find((p) => p.id === settings.pack) ?? packs[0]
  const hasLength = (n) => (pack?.word_counts?.[n] ?? 0) > 0
  const hintList = (pack?.hint_types ?? []).map((t) => HINT_LABELS[t].toLowerCase()).join(', ')

  return (
    <form
      className={`new-game${compact ? ' compact' : ''}`}
      onSubmit={(e) => {
        e.preventDefault()
        onStart(settings)
      }}
    >
      <fieldset>
        <legend>{compact ? 'Word pack' : 'Pick a word pack'}</legend>
        <div className="pack-picker">
          {packs.map((p) => (
            <label key={p.id} className={p.id === pack?.id ? 'selected' : ''} title={p.description}>
              <input
                type="radio"
                name={`pack${compact ? '-compact' : ''}`}
                value={p.id}
                checked={p.id === pack?.id}
                onChange={() => {
                  // Keep the chosen length if the new pack has words of that length.
                  const length = (p.word_counts?.[settings.length] ?? 0) > 0
                    ? settings.length
                    : LENGTHS.find((n) => p.word_counts?.[n] > 0)
                  onChange({ pack: p.id, length })
                }}
              />
              <span className="pack-icon" aria-hidden="true">{PACK_ICONS[p.id] ?? '🔤'}</span>
              <span className="pack-name">{p.name}</span>
            </label>
          ))}
        </div>
        {pack && <p className="pack-desc muted">{pack.description}</p>}
      </fieldset>

      <fieldset>
        <legend>{compact ? 'Word length' : 'Choose a word length'}</legend>
        <div className="length-picker">
          {LENGTHS.map((n) => (
            <label
              key={n}
              className={`${n === settings.length ? 'selected' : ''} ${hasLength(n) ? '' : 'disabled'}`}
            >
              <input
                type="radio"
                name={`word-length${compact ? '-compact' : ''}`}
                value={n}
                checked={n === settings.length}
                disabled={!hasLength(n)}
                onChange={() => onChange({ length: n })}
              />
              <span className="length-num">{n}</span>
              {!compact && <span className="length-sub">{n + 1} tries</span>}
            </label>
          ))}
        </div>
      </fieldset>

      <label className="switch-row">
        <span>
          <span className="switch-title">Hints</span>
          <span className="switch-sub muted">Casual mode: reveal the {hintList || 'first letter'}</span>
        </span>
        <input
          type="checkbox"
          role="switch"
          className="switch"
          checked={settings.hints}
          onChange={(e) => onChange({ hints: e.target.checked })}
        />
      </label>

      <button type="submit" className="primary" disabled={busy || !pack}>
        {busy ? 'Starting…' : 'New game'}
      </button>
    </form>
  )
}
