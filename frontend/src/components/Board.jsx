const STATE_LABEL = { correct: 'correct', present: 'in the word, wrong spot', absent: 'not in the word' }

function Tile({ letter, state, index, reveal }) {
  const label = letter
    ? `${letter.toUpperCase()}${state ? `, ${STATE_LABEL[state]}` : ''}`
    : 'empty'
  return (
    <div
      className={['tile', state, letter && !state ? 'filled' : '', reveal ? 'reveal' : '']
        .filter(Boolean)
        .join(' ')}
      style={reveal ? { animationDelay: `${index * 0.12}s` } : undefined}
      role="gridcell"
      aria-label={label}
    >
      {letter}
    </div>
  )
}

function Row({ letters, feedback, length, shake, reveal, label }) {
  return (
    <div className={`row${shake ? ' shake' : ''}`} role="row" aria-label={label}>
      {Array.from({ length }, (_, i) => (
        <Tile key={i} index={i} letter={letters[i]} state={feedback?.[i]} reveal={reveal} />
      ))}
    </div>
  )
}

/**
 * Submitted guesses, then the row being typed (if the game is live), then empty rows.
 * `revealRow` animates the most recent guess the moment it comes back from the API.
 */
export default function Board({ game, currentGuess, shake, revealRow }) {
  const { word_length: length, max_guesses: maxGuesses, guesses, status } = game
  const live = status === 'in_progress'
  const emptyRows = Math.max(0, maxGuesses - guesses.length - (live ? 1 : 0))

  return (
    <div className="board" role="grid" aria-label="Guesses" style={{ '--cols': length, '--rows': maxGuesses }}>
      {guesses.map((g, i) => (
        <Row
          key={i}
          letters={g.word}
          feedback={g.feedback}
          length={length}
          reveal={i === revealRow}
          label={`Guess ${i + 1}: ${g.word.toUpperCase()}`}
        />
      ))}
      {live && (
        <Row letters={currentGuess} length={length} shake={shake} label="Current guess" />
      )}
      {Array.from({ length: emptyRows }, (_, i) => (
        <Row key={`e${i}`} letters="" length={length} label="Empty row" />
      ))}
    </div>
  )
}
