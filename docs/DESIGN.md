# Field Guide Design System

The design language of the ForgeShell field guide, written down so any future article can look and feel the same. It's a technical book on a screen: quiet paper, a serif to read and a mono to label, and blue line-art figures on graph paper that you can click.

The reference implementation is `docs/assets/style.css` (all styles), `docs/assets/figures.js` (figure patterns) and the pages in `docs/`. When this file and the code disagree, the code wins. Copy `style.css` into a new project and start from there.

---

## 1. Principles

1. **Paper, not app.** Off-white background, no cards floating on shadows, no gradients, no rounded "SaaS" UI. Content sits on the page the way print does.
2. **Two voices.** A serif says things, a mono labels things. Body text, headings and answers are serif. Labels, metadata, buttons, code and figure annotations are mono, often uppercase with letter-spacing.
3. **One accent.** Everything interactive or important is the same blue. Red, green and amber only appear for meaning (an error, "fixed", a warning), never for decoration.
4. **Figures explain, and they're interactive.** Every hard idea gets a figure you can step through, toggle or drag. Static pictures are the exception.
5. **Show the mechanism.** Diagrams show what really happens (descriptor tables, bits in a status word, who holds which pipe end), not abstract boxes and arrows.
6. **Honest and plain.** Short sentences. Say what's true, including what's broken or missing. No hype.
7. **One topic per page.** Each chapter is its own page with previous/next links. The index page is the cover plus a table of contents.

---

## 2. Tokens

```css
:root {
  --paper: #fafafa;      /* page background */
  --card: #ffffff;       /* boxes inside figures, readouts, answer cards */
  --ink: #111113;        /* main text */
  --ink-2: #3b3b40;      /* secondary text, ledes, notes */
  --muted: #8a8a92;      /* labels, metadata */
  --faint: #b9b9c0;      /* line numbers, FIG labels, inactive things */
  --rule: #e4e4e8;       /* borders, hairlines */
  --rule-2: #efeff2;     /* lighter hairlines, inline code background */

  --blue: #2b4cf2;       /* the accent: links, active states, figure strokes */
  --blue-2: #5a74ff;
  --blue-soft: #a9b7ff;  /* faint strokes, link underlines */
  --blue-wash: rgba(43, 76, 242, 0.09);   /* highlighted fills */
  --blue-grid: rgba(43, 76, 242, 0.075);  /* graph-paper lines */

  --red: #c4302b;        /* errors, "broken" */
  --green: #23824a;      /* "fixed", "always correct" */
  --amber: #a86b00;      /* gaps, warnings, stopped */

  --serif: "Source Serif 4", "Source Serif Pro", Georgia, serif;
  --mono: "JetBrains Mono", ui-monospace, Menlo, Consolas, monospace;

  --measure: 680px;      /* reading column */
  --wide: 1040px;        /* figures, dividers, cover */
}
```

**Fonts**, loaded from Google Fonts:

```html
<link rel="preconnect" href="https://fonts.googleapis.com">
<link rel="preconnect" href="https://fonts.gstatic.com" crossorigin>
<link href="https://fonts.googleapis.com/css2?family=JetBrains+Mono:wght@400;500;600&family=Source+Serif+4:ital,opsz,wght@0,8..60,400;0,8..60,500;0,8..60,600;0,8..60,700;1,8..60,400;1,8..60,500&display=swap" rel="stylesheet">
```

Source Serif 4 has an optical-size axis, so `font-optical-sizing: auto` keeps big titles elegant and small text sturdy. JetBrains Mono **must** have ligatures off in code, or `!=` turns into `≠`:

```css
code, pre, .mono { font-variant-ligatures: none; font-feature-settings: "liga" 0, "calt" 0; }
```

---

## 3. Type scale

| Role | Font | Size / line-height | Notes |
|---|---|---|---|
| Body | serif | 18px / 1.68 (17px on phones) | `text-rendering: optimizeLegibility` |
| Cover title | serif 500 | `clamp(40px, 6.4vw, 76px)` / 1.04 | `letter-spacing: -0.02em`, max ~14ch. One italic blue word |
| Chapter title (h2) | serif 500 | `clamp(30px, 4.2vw, 44px)` / 1.12 | `letter-spacing: -0.015em` |
| Lede | serif | 20px, `--ink-2` | One sentence under the title |
| Sub-heading (h3) | mono 500 | 12px, uppercase, `0.08em` tracking, `--muted` | Section labels inside a chapter |
| Eyebrow / labels | mono | 11–12px, uppercase, `0.06–0.1em` tracking | "CHAPTER 03", "FIG_004", "IN:" |
| Inline code | mono | 0.8em, `--rule-2` background, 3px radius | `white-space: nowrap` |
| Code blocks | mono | 12.8–13px / 1.6 | |
| Notes and captions | serif | 15px / 1.55–1.6, `--ink-2` | |

Bold is 600, used sparingly for terms being defined. Italics are for emphasis and for introducing a term (*copy-on-write*).

---

## 4. Layout

- **Reading column:** `max-width: 680px`, centred. All prose lives here.
- **Wide column:** `max-width: 1040px` for figures, dividers and the cover.
- **Side gutter:** 24px on desktop, 16px on phones, set once on `.page`.
- **Cover intro:** CSS columns (`column-count: 3; column-gap: 56px; text-align: justify; hyphens: auto`), first paragraph bold. One column below 860px.
- **Breakpoints:** 1140px (figure labels go horizontal), 1000px (source reader and questions stack), 860px (columns and splits collapse), 560px (phone sizes).
- **Vertical rhythm:** dividers have 96px above and 56px below. Figures have 44px around them. Paragraphs are spaced 1.15em apart.

---

## 5. Components

### Top bar
Sticky, translucent paper (`rgba(250,250,250,.88)` plus `backdrop-filter: blur(10px)`). A hairline border appears only after scrolling (`.scrolled`, toggled by `site.js`). Brand on the left in mono uppercase (`NAME / field guide`), nav on the right in mono uppercase muted, with `aria-current="page"` turning the current link to ink.

### Divider
A row of small grey squares with a centred mono label, used between chapters and above the contents list. Made with a repeating gradient on `::before` and `::after`:

```html
<div class="divider">05 &middot; Pipes</div>
```

### Table of contents
A list with hairlines between rows. Each row is a grid of number (mono, muted), title (serif 20px) and a hint (mono 11px, faint, uppercase, right-aligned). The title turns blue on hover.

### Chapter head
```html
<header class="chapter-head">
  <span class="num">CHAPTER 05</span>   <!-- mono, blue -->
  <h2>Pipes</h2>
  <p class="lede">One sentence that frames the whole chapter.</p>
</header>
```

### Prose
`.prose` inside the reading column. Lists use muted markers. `h3` is the mono label style. A `blockquote` is a 2px blue left rule, in italics.

### Source link
A small mono blue link with an arrow, placed at the end of a paragraph to jump to the exact code:
```html
<a class="srclink" href="source.html#src/executor.c@for (int i = 0">the loop</a>
```
The `@text` form finds the first line containing that text, which survives line-number changes. `#file:123` also works.

### Figure
The signature element: a graph-paper panel with a vertical label in the left margin and a caption underneath.

```html
<figure class="fig" data-fig="pipes">
  <span class="fig-label">FIG_006</span>
  <div class="fig-body"></div>   <!-- filled by figures.js -->
  <figcaption><b>Who holds which end</b> One or two sentences that say what to do with it.</figcaption>
</figure>
```

- Graph paper is two 1px linear gradients in `--blue-grid` on a 16px grid, with a `--rule-2` border.
- The label is rotated 180° with `writing-mode: vertical-rl` at `left: -30px`, and goes horizontal below 1140px.
- Number figures in reading order: `FIG_000`, `FIG_001`, …
- The caption starts with a mono uppercase name in `<b>`, then a plain sentence.

### Controls inside figures
- `.btn`: mono 11.5px uppercase on white, 1px border, 4px radius. Hover gives a blue border and text. `aria-pressed="true"` fills it blue with white text, used for toggles and segmented choices.
- `.chip`: mono, pill-shaped, with a dashed faint border that turns solid blue on hover. Used for presets and example inputs.
- Stepper: `← PREV  3 / 10  NEXT →`. The counter is in mono muted.
- `.field`: mono 15px text input, white, 6px radius.
- Sliders: native `<input type="range">` with `accent-color: var(--blue)`, laid out as a three-column row (label, slider, `<output>` in blue).

### Readout
The white box under a figure that explains the current state. It can start with a `.tag` (mono uppercase muted) such as `TERMINAL` or `FIELD 14 · UTIME`. Keep it to one to three sentences, and change the text as the figure changes.

### IN / OUT card
A question-and-answer block, used at the end of every chapter and on the questions page:

```html
<div class="qa">
  <div class="row"><span class="lab">IN:</span><span class="q">Why is cd a builtin?</span></div>
  <div class="row"><span class="lab">OUT:</span><div class="a"><p>Answer in plain sentences.</p></div></div>
</div>
```
The question is mono, uppercase, letter-spaced. The answer is serif, 17px. The two rows are split by a hairline, and the label column is 64px wide.

### Ledger
A list of labelled findings (fixed, gap, risk). A 92px mono label column coloured by meaning (green for fixed, amber for gap), with hairlines between rows.

### Excerpt
A white code box with a mono header line (file name on the left, a note on the right) and a code block under it.

### Footer
Hairline on top, mono 11.5px muted, name on the left and links on the right.

---

## 6. SVG figure vocabulary

Every diagram uses the same small set of classes, so figures look related:

| Class | Use |
|---|---|
| `.s-line` | Main stroke: blue, 1.4px |
| `.s-dash` | Return paths and "repeat" loops: blue, dashed 4/4 |
| `.s-faint` | Secondary relations (fork lines, ownership): soft blue, dotted 2/4 |
| `.s-box` | A thing (process, file, step): white fill, blue 1.4px stroke, 3–4px radius |
| `.s-box-soft` | The *active* or changed thing: blue-wash fill |
| `.s-box-mute` | Background or inactive things: faint stroke |
| `.s-node` | A point on a timeline: white circle, blue stroke |
| `.s-fill`, `.s-fill-soft` | Solid bars (resident memory, CPU) and their soft "reserved" versions |
| `.s-text` | Mono 12px ink |
| `.s-text-sm` | Mono 10.5px muted, tracked: annotations and axis labels |
| `.s-text-blue`, `.s-text-red` | Labels that carry meaning |

Rules:
- Draw with strokes, not fills. Fill only to show "active" or "how much".
- Number steps in mono (`01`, `02`) above boxes.
- Curved connections (cubic Bézier, control points ±120px horizontally) for "points to". Straight lines with small open arrowheads for "flows to".
- No drop shadows, no gradients, no icons. Text labels instead of symbols.
- `viewBox` plus `width: 100%`, so figures scale. Keep coordinates in a ~900–1000 wide space.

HTML "cards" inside figures (`.cmd`: white, blue border, 6px radius, mono `<h4>` label and a `<dl>` of fields) suit state that has many fields: process tables, parsed structures, job lists. Highlight a changed field with a blue-wash background and blue text.

---

## 7. Interaction patterns

Pick the pattern that matches the idea:

1. **Stepper.** A sequence of states through time (fork → exec → wait, building a pipeline). Each step changes the diagram, shows the one line of code responsible, and explains it in the readout. Highlight what changed in this step.
2. **Playground.** Something with input and output (a parser, a decoder). A text field plus preset chips, including presets that *fail*, and live output.
3. **Toggle a bug.** Show the correct behaviour, then a button that breaks one thing ("parent keeps the write end") and shows the consequence in red. This teaches *why* a line exists.
4. **Simulator.** A small state machine with buttons for real actions (`Ctrl+Z`, `fg`, `bg`, `100 s pass`). Show the visible result (a terminal log) next to the hidden state (who owns the terminal), and a "behind the scenes" line listing the system calls. Disable buttons that wouldn't be possible in that state, and explain why.
5. **Sliders and formula.** Quantities (CPU %, memory). Sliders, a bar with labelled gridlines, and the formula with the current numbers filled in.
6. **Pick a row.** Reference tables (signals). Click a row, read the detail.
7. **Ambient motion.** One gentle looping animation per page at most (the dot travelling round the loop), pausing when the reader hovers.

Every figure:
- works without hover (tap and focus also work, and rows and boxes have `tabindex="0"`);
- has a sensible starting state that already teaches something;
- respects `prefers-reduced-motion` (animations jump to their end state);
- catches its own errors and shows "This figure failed to load" instead of breaking the page.

---

## 8. Motion

- One easing curve everywhere: `cubic-bezier(.2,.7,.2,1)`, 0.45s for movement, 0.15–0.2s for colour and border changes.
- New elements "pop" in: opacity 0 → 1 and translateY 4px → 0 over 0.25s.
- SVG endpoints tween over about 450ms with an ease-out cubic (the `tween()` helper in `figures.js`).
- Source deep links scroll smoothly and **flash** the target block (blue-wash fading out over 1.6s).
- **Questions wheel:** the active question sits in the vertical centre, and the others blur and fade with distance (`blur(0.9 + d·0.9 px)`, max 4.5px; opacity `0.78 − d·0.14`, min 0.12). The list glides with a 0.45s transform. Arrow keys, `j`/`k`, the mouse wheel and clicking all move it. Paper-coloured gradients fade the top and bottom edges. On phones it turns into a select menu with ↑/↓ buttons.

---

## 9. Page types

### Article index (`index.html`)
Cover (eyebrow, big title with one italic blue word, a three-column intro), a hero figure (`FIG_000`, often a recording), a "Contents" divider, then the table of contents linking to chapter pages.

### Chapter page (`<topic>.html`)
Top bar, divider (`NN · Short title`), chapter head, prose interleaved with figures, an IN/OUT card at the end, then a pager:

```html
<nav class="pager measure"><a href="prev.html">&larr; 04 &middot; Previous</a><a href="next.html">06 &middot; Next &rarr;</a></nav>
```
The first chapter's "previous" and the last chapter's "next" point back to Contents. Load `site.js` and `figures.js` at the end of `<body>`.

### Annotated source (`source.html`)
A sticky file list on the left (mono, grouped under muted uppercase headings, with a filter box). The listing on the right is made of blocks: code with line numbers on the left, a 380px note column on the right whose text stays visible while you scroll past long blocks. A block gets a blue left rule on hover. The syntax colours are quiet: blue keywords, violet types, rust strings and numbers, ochre preprocessor, grey italic comments, bold function definitions. The data is generated (see section 12).

### Questions (`questions.html`)
The blurred wheel on the left, "Common Questions." in serif, and the IN/OUT card on the right. Topic filter chips sit above, and a footer line shows `n / total · topic` plus a "read the code" link.

---

## 10. Writing voice

- Explain from first principles, then show the code. Define a term the first time it appears, in italics or bold.
- Short paragraphs, three to five sentences. One idea each.
- Prefer concrete numbers and real output: "139", "64 KB", "30,000 lines".
- Say *why* a line exists, not just what it does. If it's subtle, say what breaks without it.
- Be honest about bugs and gaps, in their own chapter.
- Use few em dashes; prefer commas, colons and full stops. Avoid filler words like "robust", "seamless", "leverage", "deep dive" and "comprehensive". No emojis.
- Captions say what to *do* with the figure ("Turn on the bug and watch…").
- End each chapter with the one question an interviewer would ask, answered in a few sentences you could say out loud.

---

## 11. Accessibility and responsiveness

- Body text contrast is ink on paper. Never put body text in `--faint`.
- Every interactive SVG group or table row is focusable and works with Enter or Space. Buttons are real `<button type="button">`.
- `aria-live="polite"` on readouts that change, and `aria-label` on SVGs and inputs.
- Focus ring: 2px blue outline, 2px offset.
- Wide things (tables, code, figures) scroll horizontally inside their own container. The page body never does.
- Respect `env(safe-area-inset-*)` in the top bar and footer.
- Light theme only, deliberately. It's paper.

---

## 12. Files and tooling

```text
docs/
  index.html            cover + contents
  <topic>.html          one page per chapter
  source.html           annotated source reader
  questions.html        IN/OUT questions with the blurred wheel
  .nojekyll             serve files as-is on GitHub Pages
  assets/
    style.css           the whole design system
    site.js             top-bar behaviour
    figures.js          every interactive figure; registry keyed by data-fig
    source.js           source reader + syntax highlighting
    source-data.js      generated: files, lines and notes
    questions.js        wheel behaviour
    questions-data.js   the questions: { cat, q, a (HTML), src }
tools/guide/
  build.py              builds source-data.js; --check fails if it's out of date
  annotations/*.txt     one notes file per source file
```

**Annotated source notes format** (`tools/guide/annotations/src__main.c.txt` for `src/main.c`):

```text
@title  One-line summary of the file
@group  Shell core

== text that appears on the first line of a block
The note. Blank lines start new paragraphs. Inline `code`, **bold**, *italic*.

== text on the first line of the next block
...
```

Anchors are matched in order, and the first must match line 1, so every line is covered. Run `python3 tools/guide/build.py` after changing code. CI runs it with `--check`.

**Adding a figure:** add `figures.<name> = function (body) { ... }` to `figures.js` using the `el()`, `sv()`, `stepper()` and `tween()` helpers. Then place `<figure class="fig" data-fig="<name>">` in a page. The loader at the bottom of `figures.js` finds and builds every figure on the page.

**Hosting:** GitHub Pages, "Deploy from a branch", `main` and `/docs`. No build step.

**Preview locally:** `python3 -m http.server -d docs 8000`, then open http://localhost:8000.

---

## 13. Checklist for a new article

- [ ] Copy `style.css`, `site.js` and the helper section of `figures.js`. Change the brand text in the top bar.
- [ ] Write the cover: eyebrow, title with one italic blue word, a three-column intro whose first paragraph is bold.
- [ ] One page per topic, each with a chapter head, prose, at least one figure, an IN/OUT card and a pager.
- [ ] Every figure has a FIG label, a caption that says what to do, a useful starting state, and works by tap and keyboard.
- [ ] Code links use `source.html#path@text`.
- [ ] Check at 1440px and 400px wide, with no horizontal page scroll and no console errors.
- [ ] Read the text once for hype words and em dashes.
