---
name: code-html-css
description: HTML and CSS rules for any web repo, with or without a framework - semantic accessible markup, tokens, shallow class selectors, layers, visible focus, reduced motion, narrow screens. Load before writing, moving or reviewing .html or .css.
disable-model-invocation: true
---

# HTML and CSS

Script side: `harness:code-js`. Match the surrounding code's comment density and idiom: `harness:code`. Long lists and examples: `references/html.md`,
`references/css.md`. A rule marked (if) applies only when the project has the thing it names.

## Files

- A page's source is several small files, one concern each: `index.html` (markup only, links the rest), CSS files (tokens, base, layout, one per component, in the layers
  below), JS as ES modules (one per concern, `<script type="module">`), data as `.json` or a `.js` data module.
  No `<style>` or `<script>` block with real content in the HTML. Split by concern, not by size.
- A product page lives in the project's folder for it. A throwaway or one-off page (a report, a mock-up, a diagram, a
  variant) gets its own folder under `/tmp/harness/<project>/<run>/`; each variant of a design round is its own folder.
- Load `harness:design` before the layout.
- When one self-contained file is required (an artifact, an attachment, a page opened from disk with no server), a small
  build script inlines the CSS and JS into it. That output is never edited by hand: fix the sources, then rebuild.
  ES modules opened from `file://` fail without a server, so such a page ships as the inlined build (`references/single-file.md`).

## HTML

- No build step for our own code unless the project has one, except the inline build for a single-file deliverable (Files). In a framework, the same rules apply to the markup its templates produce.
- Follow the file you edit for long tags.
- Native elements before `div`, `role` and `aria-*`.
- Every control has a name (`<label>` or `aria-label`).
- Hidden state uses the `hidden` attribute; the base CSS keeps `[hidden] { display: none !important }` (one of the two allowed
  `!important` uses, the other being the reduced-motion block).
- No inline `style` attribute, no inline event handlers (`onclick=`), no `title` as the only label.
- Script hooks are `data-*` attributes (or ids used only by `for`, anchors and `aria-*`), not styling classes; CSS does not select by them, except state exposed as `[data-state]`-style attributes the project documents.

## CSS

- Plain CSS unless the project has a preprocessor.
- Name by one scheme per project (component prefix such as `card`, `card-title`; or BEM): a selector starts with its
  component's name or is a state class (`is-open`, `has-error`).
- Selectors stay shallow: at most 3 compound parts. No id selectors, no element-qualified classes (`div.card`), no
  `!important` except the `[hidden]` rule and the reduced-motion block.
- (if the project defines tokens) every colour, space, radius, font size, weight, duration and z-index is `var(--name)`
  from the tokens file; a raw hex or a non-zero `px` (except 1px borders and hairlines) appears only there. Without tokens: a value used more than once is a
  custom property on `:root`.
- Logical properties (`margin-inline`, `padding-block`) over left/right; `gap` over margin hacks.
- A component that sits in several widths uses a container query; the page frame uses media queries.
- A hover affordance has a keyboard path.
- Text colour against its background meets WCAG AA (4.5:1 body, 3:1 large text and controls).
- A value's meaning goes in its custom property's name.

## Check

By keyboard, at the narrow width of `harness:design` (Checking), with reduced motion, and the contrast of each colour; read the page console.
Count `{` against `}` in each CSS file before shipping: one stray `}` silently drops every rule after it, with no error anywhere. `harness-shot` (`harness:design`, Checking) does it for the stylesheets a page links.

## Enforcing tools

Project gate first; Biome or Prettier format, Stylelint and html-validate lint. Console and screenshot only when the owner or the brief asks.

## What no tool checks

Semantics, alt-text quality, keyboard behaviour, contrast in context and the visual result: the reviewer reads the markup and looks at screenshots.
