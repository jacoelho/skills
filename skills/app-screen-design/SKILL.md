---
name: app-screen-design
description: Design and build application screens that people work in, such as dashboards, admin and back office, analytics, reports, settings, billing, inboxes, queues, list and table screens, wallets, builders and object detail pages. Use when creating or restyling any of these, in any stack, or when reviewing whether one reads as a generated template or writing and tightening its labels, hints, empty states, toasts and confirmations. Not for landing pages or marketing sites (use frontend-design:frontend-design). General chart construction stays with dataviz; KPI rows, dashboard layout and chart hue on app screens follow this skill.
argument-hint: "[screen to build, restyle or review]"
---

# App screen design

An app screen is worked in, not read once. A generated dashboard is the average of every dashboard template: nothing in
it is wrong and none of it was decided. Removing the template's devices is half the job. The other half is substance:
the product's real data, a screen that answers its one question first, and a grid whose sums close.

The guidance comes from a study of 23 desktop product screens plus testing with judges. Counts of screens are
measurements; sizes and ranges are measured or tested. A rule with no count, or marked *judgement*, comes from testing
or judgement. Treat all of it as defaults
with reasons, and break one when the product gives you a better reason.

This skill ships specifications and, for step 8, two measurement scripts, [geometry.js](scripts/geometry.js) for layout
and [consistency.js](scripts/consistency.js) for colour, typefaces, decoration and copy, with a headless runner,
[audit.mjs](scripts/audit.mjs). Build in the project's own stack and components.

## Boundaries with other skills

- **`frontend-design:frontend-design`** owns landing pages and marketing sites. On app screens, this skill's defaults win where they
  differ. A product page showing interface fragments follows `frontend-design:frontend-design` for the page and this skill for the
  insides of the fragments.
- **`dataviz`** owns chart construction: form choice, marks, axes, hover, legends, palette validation and accessibility.
  Use it for every chart. This skill owns KPI rows, dashboard layout, the chart hue (`chart-1` of the style), and the
  app-specific forms in [components.md](references/components.md). A dark theme is needed only when the chosen style is
  dark or the brief asks for one. For a dark version of a light style, use the dark default tokens, keep the style's move,
  and re-derive `accent`, `chart-1` to `chart-3` and every tint and accent pill for the dark surface.

Where `dataviz` and this skill disagree, this column wins on app screens:

| Topic | `dataviz` | On app screens |
| --- | --- | --- |
| Stat tile | optional sparkline; semibold value | No sparkline on a KPI (0 of 23 screens); value weight from the style |
| Lead figure | hero at 48px or more | Answer figure at 30-36px; nothing at 48px, which reads as a landing page |
| Figures | proportional when standalone; compact (12.9K) in tiles | Tabular on any KPI or updating value; full figures with separators |
| Dashed lines | never in grids | Gridlines stay solid, as in `dataviz`. Dashed lines are for reference lines, forecasts, pending outlines and empty slots |
| Filters | one row above the charts, never in a chart card | Screen-wide scope stays in that row. A control changing one card alone sits in that card's header |
| Bars | at most 24px thick | The row-fill list in [components.md](references/components.md) is a list row, not a chart bar |
| Status hues | never a series colour | Allowed when the series is itself polarity, such as gain and loss |

## Procedure

Do these in order. The first four decide whether the screen is any good. Keep the results of steps 1 to 4 as short notes.

### 1. Inventory

- **Objects:** what the screen shows, their fields and units.
- **Magnitudes:** how many objects, a typical amount, the range of a rate, how values move over a day and a year, and
  how small they really are for a new account.
- **People:** who opens this, how often, on what device.
- **Jobs:** what they do next from here, and which job comes up most.
- **The product's own things:** its name and mark, the scope (workspace, team, account), the people in it, and the
  objects they recognise. Plan where each appears.

Then write a small dataset the screen renders from. Use believable names and a unit on every figure. Small numbers stay
small. No lorem ipsum, Acme, John Doe or "User 1", and no vanity figures or growth on a week-old account.

### 2. One question

Write the screen's one question in a line, such as "Which deploy broke?". It decides three things:

- **What is biggest.** The largest block carries the question, and the largest figure answers the title row's sentence.
- **What comes first** in reading order.
- **What is left out.** A few numbers often need no chart.

Name the **one finding**: the fact in today's data that most needs attention, such as "the 23:28 deploy doubled the
error rate". Put it where it is read first, next to the action it drives.

List the blocks as answers to the screen's next questions. Delete any block with no question. This avoids the stock
order of KPI row, big chart, two small charts, table.

Three tests apply here:

- **Everything the brief names is on the first screen.** At 1440×900, each named block shows its header and first rows
  or its figure. Size the headline block to the question, about 200-360px tall. Cap lists at 4-6 rows with "View all", unless the
  whole list fits on the first screen, as a day's movements may.
  Time-sensitive blocks go before long tables.
- **The most frequent job is one click away.** Name it, and put its control where the answer shows. A screen with no
  control for its main job reads as a report.
- **Evidence sits beside the answer.** One line explaining the event that matters is worth more than a second chart.

### 3. Choose a style

Choose from [styles.md](references/styles.md) by how the product is used, and write one line on why. Keep the style's one
move; take every other value from the style or the [foundation](references/foundation.md). Patterns describe one source screen: where a pattern's size, colour or weight differs from the
style, the style wins.

An existing design system or brand wins: map its values onto the token roles and keep the style's colour budget and move.

### 4. Give the product a face

Correct tokens produce a well-applied kit, which judges called the top failure after four rounds. Before any markup,
choose:

- **One face option** from the style's list, visible on the first screenshot.
- **The product's mark and name** at the top of the shell, drawn for this product as a simple monogram or symbol, never a
  black square with a letter.
- **One element only this product has**, built from its own things: a marina's berth map, a bakery's sell-out strip, a
  deploy's commit as the lead of the overview. See the signature elements in
  [patterns.md](references/patterns.md) for how; invent your own unless one truly fits.
- **The style's typeface, really loaded.** A fallback to the default face lands on the default look.
- **Words of the trade** in labels and empty states ("Waiting on the customer", "Due on the 28th"), never "Items",
  "Records" or "Status".
- **People and objects as themselves.** Each person gets a stable initial and a pale tint of their own hue, as far from the
  next person's as the team's size allows, or a neutral tint where the style allows no other hue; these tints are identity, not data, and stay out of chart legends. Pictures appear only
  when they are the product's own data, such as avatars, thumbnails and cover art. There is no decorative imagery.

Two products on one style must not share a face: if the face, mark, signature element and labels would survive a
swap to a similar product, they belong to the kit, not to this product.

### 5. Build

Build the empty shell first: nav, top bar if any, canvas, title row ([layout.md](references/layout.md)). View it at 1440
and 390. Write the grid arithmetic in a comment: column count, gutter, and the sum proving cards land on the canvas
edges. Then add blocks from [patterns.md](references/patterns.md) and [components.md](references/components.md).
Build overlays, menus, form fields and tables on the native elements in [platform.md](references/platform.md), keeping
its fallback wherever a target browser lacks a feature.

Motion is feedback only: press, hover, focus, a menu opening, a row arriving. Nothing on the screen performs an entrance.

Write copy by the ladder in [tells.md](references/tells.md#copy). Open questions, notes for reviewers of this build,
prototype badges, sample-data warnings and demo controls go in the report, not on the screen. The brief, the prompt and
the implementation are instructions to you, not copy: a phrase from them reaches the screen only if the product's user
would say it, and a field or enum name never does.

### 6. Data that tells the truth

*Judgement, and judges checked every one of these.*

- **Totals are computed from rows**, never typed. Write the figures that must agree as assertions in the data file.
- **Totals and changes use the parts as shown.** Sum the rounded values on screen; a change is the difference of the two
  displayed values.
- **A fact shown twice is one variable**, and copy and annotations are built from it.
- **Every relative figure names its baseline** in the same phrase: "45 m earlier than last Sunday", never a bare "+5".
- **One name per time.** The same moment uses the same words everywhere.
- **If a caption must explain which bars are which, encode it in the chart instead.**

### 7. States

Build and view every state ([components.md](references/components.md)):

- **Each block:** empty, zero, loading, error.
- **Each row and control:** hover, selected, focus, disabled.
- **Each overlay and form field:** opening, closing, invalid after interaction, and reduced motion
  ([platform.md](references/platform.md)).
- **Each action that changes data:** its undo, or its confirmation when it cannot be undone ([components.md](references/components.md#actions)).

### 8. Check

Screenshot at 1440×900, 768 and 390px wide, plus 720×450 (1440×900 at 200%) and 320×450 (the reflow width) for
[zoom](references/layout.md#zoom), and judge the pictures: a problem visible there is real, whatever the code says.
With no browser available, say in the report that this visual check did not run.

Measure before judging geometry (*judgement*). A screenshot cannot show a 2px drift. Run the geometry script on the
rendered page, with the style's tokens and with menus, dialogs and sheets open as well as closed. It reads only the DOM,
so the stack does not matter.

- **Headless:** `node "${CLAUDE_SKILL_DIR}/scripts/audit.mjs" <url> --style <slug>` runs both scripts at 1440, 768 and 390 and
  writes a JSON report and an annotated full-page capture per width to `.geometry/`; keep that folder out of version
  control. For [zoom](references/layout.md#zoom), run again with `--widths 320,720 --height 450` to measure both layouts.
  Its capture is full-page, and the audit grows the viewport to fit a scrolling region, so it cannot show what a
  450px-tall viewport leaves: judge sticky bars on the 720×450 screenshot. If Playwright is missing, install it into a scratch
  folder (`npm i --prefix <dir> playwright`) and set `PW_DIR=<dir>`. `--wait-for <selector>` waits for content that loads after the page, `--prep <file.mjs>` opens an
  overlay before measuring (run once per overlay), `--tokens <file>` adds an existing design system's values over the
  style as `name: 12px` and `name: #hex` lines or JSON, `--fonts <list>` names a brand's typefaces in place of the style's, a style's face option (another ground or accent) is not in its block and goes in `--tokens`, the page loads in the style's theme unless `--scheme` names another, which checks colours against `--tokens` alone, `--root` names the canvas when the page has no `main`, `--containers` names elements to measure as containers, and
  `--exclude` leaves out regions laid out by data, such as a timeline, calendar or map. `--help` lists the rest.
- **Live browser:** evaluate the contents of `scripts/consistency.js` and `scripts/geometry.js` in the page, and
  call `window.__consistency({ tokens, fonts, fallbacks })` and `window.__geometry({ tokens })`. `tokens` is the foundation's "Either theme" block and its block for the style's theme, followed by the
  style's block, as text; `fonts` lists the style's typefaces and `fallbacks` the families its Type line falls back to. This is what `--style` passes. Add `rows: true` to the
  geometry call only when you need every row's measurements.

Always pass the tokens. With them, each value is checked against the tokens of its own role (`gap` for gutters, `pad`
for card insets, `radius-card` and `radius-sheet` for panels, `radius-control` for controls, `control-height`), and one
value off its token is one finding naming the nearest token. Tokens are px or rem; another unit on one of these names is
an error. In a card, `pad` is the text line once any row sits
on it. Without tokens, the script can only report values of one role close together as drift: 1-4px apart for CSS values
such as radii and heights, 2-4px for ink positions, whose glyph side bearing is up to 1px.

The script reports blocks stopping on more than one left or right edge, blocks in one band stopping on different top or
bottom edges (blocks stacked beside a tall one count as one), cards in one band whose matching rows sit on different
lines, blank bands over 40px inside a card, more than one gutter,
values off their tokens, and rows off their container's text, box, icon, label or trailing line, measured by ink from inside the container's
border. A `not-measured` finding means it found fewer than two blocks and checked no gutters or band edges (with a title
above one block, only the title's edge), or that text sits in no container, such as a plain sidebar that is not beside `main`; pass `--containers` for it. A `root` finding means
the page has no `main` and the sidebar was measured as a block. It also counts type sizes, weights, size and weight pairs, control heights and shadows, and does not check them against
the tokens: compare those counts with the [foundation](references/foundation.md) and [layout](references/layout.md), such
as 4-9 type sizes and about 3 weights. Each finding names a selector; confirm it on the capture before acting on it.

The script does not check every rule in [rows inside a container](references/layout.md#rows-inside-a-container): it
does not compare lines between containers, such as a header's and the panel below it, or check items that end partway
across a container, tab labels or optical corrections. Nor does it check borders, gaps between siblings inside a
container, or padding other than a card's inset; judge those, and the counts above, from the capture and the census. It does not read inside shadow roots or iframes, and it reads
left to right only. Judge those on the capture. No findings means none of the checks it runs failed, not that the screen
is aligned. Any position or size you report must come from this audit; with no browser that can run it, say so and call
any measurement from a screenshot approximate.

The consistency audit reports under `consistency` in the same JSON, with its own findings. It reads the whole page,
including the nav, except `--exclude` regions:

- **Colour.** Every text, fill and border colour is composited over what it sits on and matched to the nearest colour
  token; one more than ΔE 2 from every token is a `colour-off-token` finding naming the nearest. Icons (an svg up to
  32px) are checked; chart marks are counted, not checked. Without colour tokens it reports text or border colours within
  ΔE 3 of each other as drift, except one translucent colour painted over two surfaces;
  fills are left out, since a surface one tone step from the ground is about that close. A template indigo or violet,
  including a gradient stop, is reported unless it is a token. Text below 4.5:1, or 3:1 at 24px or 18.66px bold, is
  reported; disabled controls are exempt. Text on a gradient, on an image larger than an icon, over a positioned layer or
  picture, or in an endless animation is not measured, nor are its colours. A translucent or unreadable colour token
  is left out and listed under `meta.unusedTokens`.
- **Typefaces.** A family that is not available reports what renders instead; a family that is not the style's is
  reported, except a generic one such as a browser-default `monospace` or an icon font, and one the style only falls
  back to is reported as such; a third rendered family is reported.
- **Decoration and copy.** Gradients, blur, an animation that never ends outside a busy or progress region (the runner
  checks with motion on, as most people see the page, after entrance animations finish), more than one
  tracked uppercase label, uppercase table headers, eyebrows over headings, emoji, and strings matching the marketing,
  build and placeholder patterns of [tells.md](references/tells.md). A copy finding names a string to put through the
  ladder; it is not a verdict.

The census counts colours by role and lists the hues (chroma over 10) with where they sit: compare it with question 3
and the style's colour budget, which the script does not measure. It cannot tell a person's tint or a product picture's
colour from a stray one; exclude those regions or judge the finding.

Known limits of the consistency audit: it composites over white, so a page whose dark canvas comes only from
`color-scheme: dark` gives false contrast and colour findings; a generic stack such as `ui-sans-serif, system-ui` is
neither reported as off the style nor resolved to the face it renders; a select whose chevron has `background-size: auto`
is not measured; SVG `<text>` is not read; a typed acronym header such as "HTTP" is reported as uppercase; nested
(DTCG) token JSON is not read, so pass flat `name: value` pairs; and a page with thousands of pictures and positioned
layers is slow to read.

Answer these in writing:

1. Does the biggest thing answer the screen's question, is it read first, and is the largest figure the one answering the
   title row's sentence?
2. Does every block share the screen's edges? Look for a dead strip, a card stopping short, an orphan cell, or a stretched
   card with a blank band. Inside each container, does every row sit on its text, box or trailing line?
3. Is colour only on data, status, including count badges, the one primary action, person tints, and what the style's move
   assigns? Does
   the main data carry `chart-1`? Does the face show on
   the first screen?
4. Do the numbers add up and line up digit for digit? Recompute totals and changes from displayed values, check every
   fact shown twice, and confirm each relative figure names its baseline.
5. Does every zero look like a zero and every missing value like a dash? Does every count badge sit on a queue that needs
   action, with its noun clear?
6. Does every legend swatch match its mark? Does any label collide with a line or another label?
7. On the phone, is the nav folded away, and does each block still answer its question?
8. Does every block the brief names show on the first screen, with the most frequent job one click away?
9. Does every overlay close with Escape, and with an outside click where intended, and return focus to the control that
   opened it?
10. Does every animation, border, badge, icon and label orient the person, show a state that can change, or lead to an
    action? Is any word on screen from the brief, the stack or the data model rather than the person's task?

Then check against [tells.md](references/tells.md). Fix the worst three and look again, three rounds at most.

### 9. Report

Tell the user, briefly: the style and why; the face and the signature element; each screen's one question; rules you
deliberately broke and why; the sample data to replace, listed so it can be found; and the open questions left for the
owner.

## Reviewing an existing screen

*Judgement.* A review is read-only unless the user asks for changes. When making them, keep every accessible name and
visible form label, edit text from a translation file or CMS at its source, and list any claim the code cannot verify
(customer counts, uptime, ratings) for the owner instead of rewriting it.

1. Infer steps 1 and 2 from the screen: who opens it, its one question and its one finding. If the screen does not answer
   its question, that is the first finding.
2. Name the style or design system it is closest to, so the geometry audit has tokens to map to.
3. Run step 8: screenshots, the geometry audit and the questions, then [tells.md](references/tells.md).
4. Report at most seven findings, worst first. Each gives:
   - **Severity:** *critical* if the screen hides or misrepresents its job; *high* if the structure is fragmented, such
     as two grids or mixed gutters; *medium* for polish, such as drift or a peer button off size; *low* for refinement.
   - **Evidence:** what is visible or measured, never "feels off".
   - **Rule:** the default it breaks, from this skill or its references.
   - **Fix:** the change, preferring a rule over a single element. One gutter, one edge or one radius family fixes more
     than any single card.
   - **Confidence:** measured, seen in a screenshot, or inferred from code.
5. Name what works when it is deliberate, such as the face or a signature element, so a fix does not remove it.

## Limits of the evidence

The study has 23 desktop screens, with no phone screens, no loading or error states, one settings page, no inbox and no
dense operations table. Those areas are judgement. Scores came from judges, so treat them as signals, not proof.
