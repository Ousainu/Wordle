const RANK = { absent: 1, present: 2, correct: 3 }

/** Best state seen for each letter across all guesses: correct > present > absent. */
export function letterStates(guesses) {
  const states = {}
  for (const { word, feedback } of guesses) {
    ;[...word].forEach((ch, i) => {
      const s = feedback[i]
      if (!states[ch] || RANK[s] > RANK[states[ch]]) states[ch] = s
    })
  }
  return states
}
