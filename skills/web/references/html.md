# HTML reference

## Controls
- Icon-only button: `aria-label` and the icon `aria-hidden="true"`.
- A dialog is `<dialog>`; focus moves in on open and returns to the opener on close.
- Live updates that the user must hear use `aria-live="polite"` on a container that exists from page load.

## Images and media
- A chart: `alt` gives the conclusion, the data sits in a table or the text beside it.
- Set `width` and `height` (or an aspect ratio) so the page does not shift while loading; `loading="lazy"` below the
  fold.

## Hooks and state
- State read by assistive tech is an ARIA attribute (`aria-expanded`, `aria-pressed`, `aria-current`); styling may use
  the same attribute selector. Visual-only state is a class.
- Tooltips: text lives in an attribute or element the script reads; the control still has its own accessible name.

## Framework markup
Keys, ids and `htmlFor` follow the framework; ids stay unique when a component repeats.
