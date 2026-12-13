const LENGTHS = [5, 6, 7, 8]

export default function NewGame({ length, onLengthChange, onStart, busy, compact = false }) {
  return (
    <form
      className={`new-game${compact ? ' compact' : ''}`}
      onSubmit={(e) => {
        e.preventDefault()
        onStart(length)
      }}
    >
      <fieldset>
        <legend>{compact ? 'Word length' : 'Choose a word length'}</legend>
        <div className="length-picker">
          {LENGTHS.map((n) => (
            <label key={n} className={n === length ? 'selected' : ''}>
              <input
                type="radio"
                name="word-length"
                value={n}
                checked={n === length}
                onChange={() => onLengthChange(n)}
              />
              <span className="length-num">{n}</span>
              {!compact && <span className="length-sub">{n + 1} tries</span>}
            </label>
          ))}
        </div>
      </fieldset>
      <button type="submit" className="primary" disabled={busy}>
        {busy ? 'Starting…' : 'New game'}
      </button>
    </form>
  )
}
