---
name: web
description: HTML and CSS rules for file layout, markup, selectors, tokens and checks. Load before writing, moving or reviewing any .html or .css file.
---

# HTML and CSS

No comments; class and `data-*` names written whole, so grep finds them (`harness:code`). Scripts: `harness:js`. Load `harness:design` before a layout. More: `references/html.md`, `references/css.md`.

## Files

- Several small files, one concern each: markup-only `index.html`, CSS by layer (tokens, base, layout, one per component), ES modules (`type="module"`), data as `.json` or `.js`. No real `<style>` or `<script>` blocks.
- Throwaway pages (report, mock-up, variant) get their own folder under `/tmp/harness/<project>/<run>/`, one per variant.
- A single-file deliverable (artifact, attachment, `file://`, where ES modules fail) is built by a small script that inlines CSS and JS; never hand-edit it (`references/single-file.md`). No other build step unless the project has one.

## HTML

- Native elements before ARIA; every control named; no `title` as the only label.
- Hidden state uses `hidden`, with `[hidden] { display: none !important }` in base CSS.
- No inline `style` or `on*=` handlers. Script hooks are `data-*` (ids only for `for`, anchors, `aria-*`); CSS selects by them only for documented state attributes.

## CSS

- Plain CSS unless a preprocessor is there. One naming scheme (`card`, `card-title`, or BEM); state classes `is-*`, `has-*`.
- At most 3 compound parts; no id or element-qualified (`div.card`) selectors. `!important` only for `[hidden]` and reduced motion.
- With project tokens, every colour, space, radius, font size, weight, duration and z-index is `var(--name)`; raw hex or non-zero `px` (except 1px borders) only in the tokens file. Without tokens, a repeated value is a `:root` property. Units go in the name.
- Logical properties, `gap`; container queries for components, media queries for the page frame.
- WCAG AA contrast; visible focus; reduced motion honoured; hover has a keyboard path.

## Check

- Keyboard, narrow width (`harness:design`), reduced motion, contrast.
- Count `{` against `}` per CSS file: a stray `}` silently drops the rules after it. `harness-shot` does this for linked stylesheets.
- Project gate; else Biome or Prettier, Stylelint, html-validate. Console and screenshot only when the owner or brief asks.
