const STATUS_TEXT = { in_progress: 'In progress', won: 'Won', lost: 'Lost' }

function timeAgo(iso) {
  const secs = Math.round((Date.now() - new Date(iso).getTime()) / 1000)
  if (secs < 60) return 'just now'
  const mins = Math.round(secs / 60)
  if (mins < 60) return `${mins}m ago`
  const hrs = Math.round(mins / 60)
  if (hrs < 24) return `${hrs}h ago`
  return `${Math.round(hrs / 24)}d ago`
}

export default function GameList({ games, currentId, onSelect }) {
  if (!games.length) return <p className="muted">No games yet.</p>
  return (
    <ul className="game-list">
      {games.map((g) => (
        <li key={g.id}>
          <button
            type="button"
            className={`game-item${g.id === currentId ? ' current' : ''}`}
            onClick={() => onSelect(g.id)}
            aria-current={g.id === currentId ? 'true' : undefined}
          >
            <span className={`badge ${g.status}`}>{STATUS_TEXT[g.status]}</span>
            <span className="game-meta">
              <strong>
                {g.pack.name} · {g.word_length} letters
              </strong>
              <span className="muted">
                {g.guess_count}/{g.max_guesses} guesses
                {g.hints_used > 0 && ` · 💡${g.hints_used}`} · {timeAgo(g.updated_at)}
              </span>
            </span>
            {g.answer && <span className="game-answer">{g.answer}</span>}
          </button>
        </li>
      ))}
    </ul>
  )
}
