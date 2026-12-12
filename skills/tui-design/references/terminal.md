# Terminal interaction and visual design

Framework-neutral guidance for how a TUI behaves and reads. Framework mechanics live in the per-framework references.

## Contents

- [Terminal constraints](#terminal-constraints)
- [Visual thesis and hierarchy](#visual-thesis-and-hierarchy)
- [Spacing, alignment and borders](#spacing-alignment-and-borders)
- [Responsive tiers](#responsive-tiers)
- [Input and focus](#input-and-focus)
- [Colour and style roles](#colour-and-style-roles)
- [Glyphs, text and cell width](#glyphs-text-and-cell-width)
- [Feedback and overlays](#feedback-and-overlays)
- [Failure patterns](#failure-patterns)
- [Verification matrix](#verification-matrix)

## Terminal constraints

Expect all of these:

- small panes and live resize;
- unknown background and palette;
- no colour, 16 colours, 256 colours or true colour;
- Unicode, emoji, combining marks and double-width glyphs whose width varies by terminal and font;
- keyboard-only use, with mouse input optional or absent;
- remote latency and limited redraw throughput;
- copied text and logs that outlive the session.

Set a documented minimum size. Below it, render one concise message stating the required size instead of a corrupted
layout. The initial frame can render before the first size is known, so that state must render safely too.

## Visual thesis and hierarchy

Before changing composition, state the design in one sentence:

```text
<density> <task type> with <task locus>, <chrome policy>, <accent policy>, and <focus treatment>
```

For example: "Dense inspection workspace with one dominant log pane, muted chrome, one accent, and a focused-border
treatment." Reject additions that bring a second spacing, border, glyph or colour system.

Order attention to match the order of decisions: task locus, then current mode, focus, selection and operation state,
then the next useful action, supporting context, and decoration last. Build hierarchy with position and space first,
then text emphasis, border strength, and colour. Keep most cells in the terminal's default foreground and background
and reserve strong emphasis for focus, selection, the primary action and meaningful status.

Give the task locus more area. Equal panes are right only when comparison is the task. Visual weight comes from
density, bright colour, inverse video, borders and motion as well as area. At wide sizes, cap line length or show
useful context instead of stretching everything; do not fill space with low-value metrics.

## Spacing, alignment and borders

Rows are scarcer than columns, so define horizontal and vertical spacing separately. A starting grammar, treated as
project tokens:

| Relationship | Horizontal | Vertical |
| --- | --- | --- |
| Attached (one control or value) | 0 cells | 0 rows |
| Related (one group) | 1 cell | 0 rows |
| Separate group | 2 cells | 1 row when space permits |
| Overlay inset from terminal edge | at least 1 cell | at least 1 row |

- Spacing within a group is smaller than spacing between groups.
- The parent owns gaps between regions; a component owns its internal padding.
- A hidden region takes its gap and border with it.
- Every empty strip groups, separates, emphasises, or absorbs resize. A strip left over by a layout constraint is a
  defect.

Align repeated structure to shared columns: pane titles and content starts, labels and values, table columns, footer
help. Reserve columns for optional markers, line numbers and scrollbars so they do not shift content when they appear.
Moving focus changes the style of an existing border, title or marker; it never adds or removes borders, padding or
columns, because that moves the content under the user's eye.

Use a border only for focus or navigation ownership, a blocking overlay, an independently scrolling region, or a group
that spacing cannot express. Prefer one shared edge or a gutter between neighbours. Avoid nested boxes repeating one
boundary, doubled adjacent edges, decorative titles, and mixed box-drawing families.

## Responsive tiers

Define tiers by composition policy, with breakpoints derived from the content's real minimum geometry:

| Tier | Policy |
| --- | --- |
| Wide | Task locus stays dominant; add only valuable context |
| Normal | Full visual system and spacing |
| Compact | Tighten optional spacing, shorten secondary labels |
| Narrow | Keep only regions at their useful minimum; stack or navigate to hidden ones |
| Below minimum | One concise size requirement |

Remove decoration first, then repeated help and redundant labels, then secondary metadata, then optional context. Never
remove focus indication, errors, cancel, or task-critical controls. Do not keep a split layout after either side is too
narrow to do its job. Resizing across a breakpoint keeps selection, input, focus and scroll position.

## Input and focus

- Every essential action works from the keyboard.
- Define scopes: global, view, list, item, text entry, dialog, transient mode. Keep a key's meaning stable across
  screens; when a mode changes it, make the mode unmistakable.
- A key handled by a focused text input is not reinterpreted as a global shortcut. Reserve the few global keys (quit,
  cancel) explicitly and test them in every focus context.
- `Esc` backs out one level at a time: cancel the transient edit, then close the overlay, then leave the mode, then
  offer exit. It never skips a level.
- No unmodified single-key destructive action. Require a sequence, a confirmation, or a reliable undo.
- Closing a dialog or overlay returns focus to the control that opened it. Removing the focused item, replacing data,
  or resizing moves focus to an explicit valid target.
- In raw mode Ctrl+C arrives as a key, separate from an OS interrupt. Decide per mode whether it is text, cancel or quit.
- Support paste as its own input event; do not capture common terminal shortcuts without reason.
- A command key and a help or menu entry invoke the same action: one place defines availability and execution.

Selection is not focus. A list keeps its selected row while focus moves to a details pane; render both honestly, so a
selected row in an unfocused pane does not look like the focus owner. Keep stable domain identity separate from a
widget's cursor index, and reconcile selection by identity after filter, delete, reload or resize.

## Colour and style roles

Define roles before colours, and keep them in one theme instead of per-component colours:

| Role | Use |
| --- | --- |
| text | primary content |
| muted | metadata, inactive help |
| heading | section identity |
| border, border-focus | ordinary structure; current keyboard owner |
| selected | current item in a collection |
| modified | unsaved or changed |
| disabled | unavailable action |
| success, warning, error | operation outcomes |

- Start with a design that works in monochrome. Pair every colour with a marker, label, modifier, border or position.
- Neutrals dominate; use one accent family plus status roles unless the product documents more.
- Prefer the terminal's default foreground and background; do not assume black or white.
- Check a light background, a dark background, and a 16-colour fallback. A colour that only works in true colour is a
  defect on most remote sessions.
- Honour a non-empty `NO_COLOR` unless the user configured otherwise.
- Large bright regions fatigue and vary across themes; use saturated colour sparingly.
- Define precedence for states that coexist (focused and selected, selected and modified, selected and error, disabled
  and focused) in one style-composition function, not by incidental style-application order.

## Glyphs, text and cell width

- Measure displayed width in cells for alignment, truncation and wrapping. Byte length and code-point count are wrong
  for CJK, emoji and combining marks.
- One family each for selection markers, disclosure, arrows, checkboxes or status, and box drawing, with ASCII
  fallbacks where required. Do not mix ASCII, emoji and icon-font glyphs without a product decision.
- Keep capitalisation, punctuation, key notation (`Ctrl+S`, `Esc`, `?`) and terminology consistent.
- Truncate with a visible marker and keep the full value reachable. Do not cut the only distinguishing suffix of a
  path or identifier.
- Branding never displaces orientation, state or recovery.

## Feedback and overlays

| State | Presentation |
| --- | --- |
| Field validation | Next to the field; entered value kept |
| Short success | Bounded, deduplicated status in a reserved row |
| Long operation | Persistent progress near the affected region, with a visible cancel |
| Blocking decision | One focused overlay stating the consequence, with confirm and cancel |
| Degraded or stale data | Persistent until resolved or acknowledged |

- Keep usable content visible during background work. Use a spinner only when progress is unknowable; show counts or
  percentages when it is.
- Say what is loading, why a result is empty, what is stale, what failed, and which limit was hit. Empty states are
  compact and say what to do next.
- Reserve a status row when transient messages would otherwise reflow the layout.
- Announce when a filter, sort or mode change alters what commands operate on.
- On quit with unsaved work, state what is unsaved and offer save, discard or cancel.
- Persistent help shows the few most relevant context-valid keys; a help overlay holds the rest. Show a pending chord
  prefix while waiting for the next key.
- Overlays: route keys to the top blocking layer, show only one blocking layer, size it to content and terminal with an
  inset, keep confirm and cancel keyboard-reachable, quiet the base view without erasing it.

## Failure patterns

- Box soup: every element enclosed because grouping was never decided.
- Equal-weight dashboard: unrelated panes equally loud.
- Rainbow semantics: each component picks its own bright colour.
- Footer landfill: permanent help listing every key.
- Squeezed split: panes kept below useful width.
- Orphan chrome: borders, headings or gaps left after their content is hidden.
- Marker jitter: optional markers shift content.
- Static-frame success: one good frame hides broken focus, state or resize behaviour.

## Verification matrix

Approve visual work from rendered output, not layout code. Text captures prove content and geometry; only a real
terminal shows palette, font and modifier appearance.

| Dimension | Cases |
| --- | --- |
| Size | minimum, 80x24 where relevant, normal, wide, one cell below, at and above each breakpoint, live resize |
| Input | keyboard only, mouse if supported, paste, repeated keys |
| Colour | monochrome, 16 colours, light background, dark background |
| Text | empty, long paths and labels, Unicode, double-width glyphs, combining marks |
| Data | zero, one, many, more than the viewport, rapidly updating |
| State | loading, partial, error, retry, success, cancelled, unsaved exit |
| Navigation | every pane, overlay open and close, focus restoration, the `Esc` ladder |

Drop rows the application cannot represent; do not invent states to fill the matrix. Check the smallest and normal
captures for clipped labels, border collisions, ambiguous focus, orphaned headings and help overflow.
