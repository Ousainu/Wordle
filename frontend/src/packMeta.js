// Display-only details for word packs. The pack list itself comes from GET /packs.
export const PACK_ICONS = {
  classic: '🔤',
  science: '🔬',
  vocabulary: '📖',
  geography: '🌍',
  pop_culture: '🎬',
  mixed: '🎲',
}

// Used if /packs can't be loaded, so the classic game still works.
export const FALLBACK_PACKS = [
  {
    id: 'classic',
    name: 'Classic',
    description: 'Everyday words, the original way to play',
    word_counts: { 5: 1, 6: 1, 7: 1, 8: 1 },
    hint_types: ['first_letter'],
  },
]

export const HINT_LABELS = {
  category: 'Category',
  first_letter: 'First letter',
  clue: 'Clue',
}
