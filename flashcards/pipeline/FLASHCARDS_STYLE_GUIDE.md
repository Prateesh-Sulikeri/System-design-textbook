# House Style Guide — Flashcards

You are producing ONE chapter's flashcard deck — a set of atomic recall cards for spaced-repetition
study. Unlike Important Notes, this artifact is deliberately **derivative**: its job is to help a
reader memorize what the Main Textbook chapter (and, if available, its Important Notes entry)
already teaches, in the book's own wording — not to independently re-derive the material.

## Source material

- `textbook/chapters/chNN_<slug>.md` — required. Draw primarily from Core Theory, Trade-offs,
  Common Mistakes, and Summary.
- `notes/chapters/chNN_<slug>.md` — optional, only if that chapter's `Notes-Status` is `done`.
  Its "Must-Know Interview Points," "Common Interview Questions," and "One-Page Cheat Sheet"
  sections are pre-distilled and often convert almost directly into cards.

Never invent a fact that isn't stated in one of these two files.

## Card schema

Each chapter's deck is a JSON array written to `flashcards/cards/chNN_<slug>.json`:

```json
[
  {
    "id": "ch01-01",
    "front": "What three outcomes can a client not distinguish after a request times out?",
    "back": "The server crashed before processing, processed successfully but lost the response, or is still processing.",
    "tags": ["ch01", "timeouts"]
  }
]
```

- `id`: `ch<NN>-<seq>`, zero-padded chapter number, two-digit sequence starting at `01`.
- `front`: a single question, ≤ ~15 words. No yes/no questions ("Is TCP reliable?") — ask for the
  fact itself ("What does TCP guarantee, and what does it not guarantee?").
- `back`: 1-3 sentences, the real answer, not an essay.
- `tags`: the chapter tag (`ch<NN>`) plus 1-3 short topic tags (lowercase, hyphenated).

## Writing rules

- One atomic fact per card. If a sentence teaches two facts, split it into two cards.
- No duplicate facts across cards in the same deck.
- Prefer the exact terminology the chapter uses, since the reader is being quizzed on the book's
  own vocabulary, not a paraphrase.
- Target 15-30 cards per chapter, scaling with chapter length/density — thin chapters shouldn't be
  padded to hit 15; dense chapters can exceed 30 if the material genuinely supports it.
- Skip narrative content (Historical Background stories, motivational framing) — cards test facts,
  definitions, formulas, decision rules, and trade-offs, not prose.

## Output

Write only the JSON array described above to `flashcards/cards/chNN_<slug>.json` — no markdown,
no commentary, no trailing text. The file must parse as valid JSON.
