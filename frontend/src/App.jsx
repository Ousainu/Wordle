import { useCallback, useEffect, useRef, useState } from 'react'
import { api } from './api'
import Board from './components/Board'
import Keyboard from './components/Keyboard'
import NewGame from './components/NewGame'
import GameList from './components/GameList'
import ThemeToggle from './components/ThemeToggle'
import HintPanel from './components/HintPanel'
import { FALLBACK_PACKS, PACK_ICONS } from './packMeta'
import './App.css'

const CURRENT_GAME_KEY = 'wordle.currentGameId'
const SETTINGS_KEY = 'wordle.newGameSettings'
const DEFAULT_SETTINGS = { pack: 'classic', length: 5, hints: false }

function loadSettings() {
  try {
    return { ...DEFAULT_SETTINGS, ...JSON.parse(localStorage.getItem(SETTINGS_KEY)) }
  } catch {
    return DEFAULT_SETTINGS
  }
}

const WIN_WORDS = ['Genius!', 'Magnificent!', 'Impressive!', 'Splendid!', 'Great!', 'Nice!', 'Phew!']

function winMessage(guessCount, maxGuesses) {
  // Last-turn wins are always "Phew!"; earlier ones step through the list.
  if (guessCount === maxGuesses) return WIN_WORDS.at(-1)
  return WIN_WORDS[Math.min(guessCount - 1, WIN_WORDS.length - 2)]
}

export default function App() {
  const [game, setGame] = useState(null)
  const [games, setGames] = useState([])
  const [guess, setGuess] = useState('')
  const [packs, setPacks] = useState(FALLBACK_PACKS)
  // Choices for the next game; remembered between visits.
  const [settings, setSettings] = useState(loadSettings)
  const [toast, setToast] = useState(null)
  const [shake, setShake] = useState(false)
  const [revealRow, setRevealRow] = useState(-1)
  const [busy, setBusy] = useState(false)
  const [loading, setLoading] = useState(true)
  const toastTimer = useRef()

  // Key presses can arrive faster than React re-renders, so input handling reads
  // these refs (always current) instead of possibly stale state from a closure.
  const gameRef = useRef(null)
  const guessRef = useRef('')
  const busyRef = useRef(false)
  const showGame = useCallback((g) => {
    gameRef.current = g
    setGame(g)
  }, [])
  const updateGuess = useCallback((g) => {
    guessRef.current = g
    setGuess(g)
  }, [])
  const updateBusy = (b) => {
    busyRef.current = b
    setBusy(b)
  }

  const showToast = useCallback((text, ms = 1800) => {
    clearTimeout(toastTimer.current)
    setToast(text)
    if (ms) toastTimer.current = setTimeout(() => setToast(null), ms)
  }, [])

  const refreshGames = useCallback(async () => {
    try {
      setGames(await api.listGames())
    } catch {
      /* the list is a convenience; the board still works without it */
    }
  }, [])

  const openGame = useCallback(
    (g) => {
      showGame(g)
      updateGuess('')
      setRevealRow(-1)
      localStorage.setItem(CURRENT_GAME_KEY, g.id)
      // Drop focus from whatever button opened the game, so Enter submits guesses
      // instead of pressing "New game" again.
      document.activeElement?.blur()
      window.scrollTo({ top: 0, behavior: 'smooth' }) // on phones the picker sits below the board
    },
    [showGame, updateGuess],
  )

  const changeSettings = (changes) =>
    setSettings((prev) => {
      const next = { ...prev, ...changes }
      localStorage.setItem(SETTINGS_KEY, JSON.stringify(next))
      return next
    })

  useEffect(() => {
    api.listPacks().then(setPacks, () => {
      /* keep the classic-only fallback */
    })
  }, [])

  // Resume the last game this browser played, or the most recent unfinished one.
  useEffect(() => {
    let cancelled = false
    ;(async () => {
      try {
        const list = await api.listGames()
        if (cancelled) return
        setGames(list)
        const saved = localStorage.getItem(CURRENT_GAME_KEY)
        const id = list.some((g) => g.id === saved)
          ? saved
          : list.find((g) => g.status === 'in_progress')?.id
        if (id) {
          const g = await api.getGame(id)
          if (!cancelled) openGame(g)
        }
      } catch (err) {
        if (!cancelled) showToast(err.message, 0)
      } finally {
        if (!cancelled) setLoading(false)
      }
    })()
    return () => {
      cancelled = true
    }
  }, [openGame, showToast])

  const startGame = async (opts) => {
    updateBusy(true)
    try {
      openGame(await api.createGame(opts))
      setToast(null)
      refreshGames()
    } catch (err) {
      showToast(err.message, 3000)
    } finally {
      updateBusy(false)
    }
  }

  const selectGame = async (id) => {
    if (id === game?.id) return
    try {
      openGame(await api.getGame(id))
      setToast(null)
    } catch (err) {
      showToast(err.message, 3000)
      refreshGames()
    }
  }

  const revealHint = async (type) => {
    const current = gameRef.current
    updateBusy(true)
    try {
      showGame(await api.revealHint(current.id, type))
      refreshGames()
    } catch (err) {
      showToast(err.message, 3000)
    } finally {
      updateBusy(false)
    }
  }

  const rejectGuess = (text) => {
    setShake(true)
    setTimeout(() => setShake(false), 500)
    showToast(text)
  }

  const submitGuess = async () => {
    const game = gameRef.current
    const word = guessRef.current
    if (word.length < game.word_length) return rejectGuess('Not enough letters')
    updateBusy(true)
    try {
      const updated = await api.submitGuess(game.id, word)
      showGame(updated)
      updateGuess('')
      setRevealRow(updated.guesses.length - 1)
      const revealMs = game.word_length * 120 + 500
      if (updated.status === 'won') {
        setTimeout(() => showToast(winMessage(updated.guesses.length, updated.max_guesses)), revealMs)
      } else if (updated.status === 'lost') {
        setTimeout(() => showToast(updated.answer.toUpperCase(), 3000), revealMs)
      }
      refreshGames()
    } catch (err) {
      if (err.status === 422) rejectGuess(err.message)
      else if (err.code === 'game_over') openGame(await api.getGame(game.id))
      else showToast(err.message, 3000)
    } finally {
      updateBusy(false)
    }
  }

  const playing = game?.status === 'in_progress'

  const handleKey = (key) => {
    const game = gameRef.current
    const current = guessRef.current
    // While a guess is in flight its row is still on screen, so hold all input.
    if (game?.status !== 'in_progress' || busyRef.current) return
    if (key === 'enter') submitGuess()
    else if (key === 'backspace') updateGuess(current.slice(0, -1))
    else if (/^[a-z]$/.test(key) && current.length < game.word_length) updateGuess(current + key)
  }

  // Physical keyboard. A ref keeps one listener bound while always calling the latest handler.
  const handleKeyRef = useRef(handleKey)
  useEffect(() => {
    handleKeyRef.current = handleKey
  })
  useEffect(() => {
    const onKeyDown = (e) => {
      if (e.ctrlKey || e.metaKey || e.altKey) return
      const tag = e.target.tagName
      if (tag === 'INPUT' || tag === 'TEXTAREA' || tag === 'SELECT') return
      if (tag === 'BUTTON' && (e.key === 'Enter' || e.key === ' ')) return // let the button act
      const key = e.key.toLowerCase()
      if (key === 'enter' || key === 'backspace' || /^[a-z]$/.test(key)) {
        e.preventDefault()
        handleKeyRef.current(key)
      }
    }
    window.addEventListener('keydown', onKeyDown)
    return () => window.removeEventListener('keydown', onKeyDown)
  }, [])

  return (
    <div className="app">
      <header className="topbar">
        <h1>Wordle</h1>
        <div className="topbar-right">
          {game && (
            <span className="game-info">
              <span aria-hidden="true">{PACK_ICONS[game.pack.id]}</span> {game.pack.name} ·{' '}
              {game.word_length} letters · {game.max_guesses} tries
            </span>
          )}
          <ThemeToggle />
        </div>
      </header>

      <div className="toast-area" aria-live="polite">
        {toast && <div className="toast">{toast}</div>}
      </div>

      <div className="layout">
        <main className="play">
          {loading ? (
            <p className="muted">Loading…</p>
          ) : game ? (
            <>
              <HintPanel game={game} onReveal={revealHint} busy={busy} />
              <Board game={game} currentGuess={guess} shake={shake} revealRow={revealRow} />
              {!playing && (
                <div className={`result ${game.status}`} role="status">
                  {game.status === 'won' ? (
                    <p>
                      Solved in <strong>{game.guesses.length}</strong> of {game.max_guesses}{' '}
                      guesses.
                    </p>
                  ) : (
                    <p>
                      Out of guesses. The word was{' '}
                      <strong className="answer">{game.answer}</strong>.
                    </p>
                  )}
                  {game.clue && <p className="result-clue muted">{game.clue}</p>}
                  <button
                    type="button"
                    className="primary"
                    onClick={() =>
                      startGame({
                        pack: game.pack.id,
                        length: game.word_length,
                        hints: game.hints_enabled,
                      })
                    }
                    disabled={busy}
                  >
                    Play again ({game.pack.name}, {game.word_length} letters)
                  </button>
                </div>
              )}
              <Keyboard guesses={game.guesses} onKey={handleKey} disabled={!playing || busy} />
            </>
          ) : (
            <div className="welcome">
              <h2>Guess the hidden word</h2>
              <p className="muted">
                Pick a topic and 5 to 8 letters. You get one more try than there are letters.{' '}
                <span className="legend">
                  <span className="dot correct" /> right spot
                  <span className="dot present" /> wrong spot
                  <span className="dot absent" /> not in word
                </span>
              </p>
              <NewGame
                packs={packs}
                settings={settings}
                onChange={changeSettings}
                onStart={startGame}
                busy={busy}
              />
            </div>
          )}
        </main>

        <aside className="sidebar">
          {game && (
            <section>
              <h2>New game</h2>
              <NewGame
                compact
                packs={packs}
                settings={settings}
                onChange={changeSettings}
                onStart={startGame}
                busy={busy}
              />
            </section>
          )}
          <section>
            <h2>Your games</h2>
            <GameList games={games} currentId={game?.id} onSelect={selectGame} />
          </section>
        </aside>
      </div>
    </div>
  )
}
