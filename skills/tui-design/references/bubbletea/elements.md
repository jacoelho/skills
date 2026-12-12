# Bubble Tea v2 elements: Bubbles and Lip Gloss

Bubbles components, Lip Gloss styling and layout, the v2 colour model, and overlays. Checked against
`charm.land/bubbles/v2` v2.2.2 and `charm.land/lipgloss/v2` v2.1.1. Apply companion guidance only when the target
imports that companion; do not add one silently.

## Contents

- [Interaction versus presentation](#interaction-versus-presentation)
- [Use installed Bubbles](#use-installed-bubbles)
- [Size and focus children](#size-and-focus-children)
- [Lists, tables and viewports](#lists-tables-and-viewports)
- [Styles and measurement](#styles-and-measurement)
- [Colour: background, profile, downsampling](#colour-background-profile-downsampling)
- [Overlays with Canvas and Layer](#overlays-with-canvas-and-layer)

## Interaction versus presentation

Bubbles are interactive models: they own state, handle `tea.Msg`, return a new model and a `tea.Cmd`, and render a
string. Lip Gloss styles, measures, joins and places strings; it owns no focus, keys or commands. The flow is
root `Update` to the targeted Bubble's `Update` (keeping model and command), then root `View` to child view strings,
Lip Gloss composition, and one `tea.View`. Do not invent a common component interface to hide the difference.

## Use installed Bubbles

When Bubbles v2 is present, use its component before building one: `textinput` and `textarea` (Unicode-aware
editing and cursor; `textarea` gained selection in v2.2.0), `key` and `help`, `list`, `table`, `paginator`,
`viewport`, `spinner`, `progress`, `timer`, `stopwatch`, `filepicker`, and `tree` (added in v2.2.0). Do not
keep a home-grown editor beside its Bubbles replacement, and do not add Bubbles only to avoid a small direct model.

Bubbles v2.2.2 fixed many cursor, grapheme and offset defects in `textinput`, `textarea`, `table`, `list` and
`viewport`; before working around a component bug, check whether the target's version predates the fix.

Bubbles v2 styles take the background darkness explicitly, for example `help.DefaultStyles(isDark)`,
`textinput.DefaultStyles(isDark)`, `tree.DefaultStyles(isDark)`. Feed them from `tea.BackgroundColorMsg` (below).

## Size and focus children

The parent owns placement between regions; a child owns only its internal state. Compute each child's width and height
after fixed chrome, borders, padding and gaps, and update size-bearing children (`list.Model.SetSize`,
`viewport`, `help.Model.SetWidth`) when the window or tier changes. Do not change padding or border width on focus
movement, and do not let a hidden component keep receiving keys or ticks.

Focus calls return commands; return them:

```go
func (m model) focusSearch() (model, tea.Cmd) {
	m.focus = focusSearch
	return m, m.search.Focus()
}
```

## Lists, tables and viewports

Keep stable domain selection separate from a Bubble's cursor index when selection has meaning. On filter, delete, reload
or resize, reconcile by identity, clamp pagination and viewport offsets, and make truncation and loading visible.

A Bubble clipping its output does not bound your work. For large collections and logs, keep a bounded domain index and
build only the visible window; do not build a full styled string and hand it to a `viewport`
to clip. Use a `table` only for column comparison, with identity and status before optional columns.

## Styles and measurement

Keep a small theme of semantic roles (see [terminal design](../terminal.md#colour-and-style-roles)) as Lip Gloss
styles in one place; do not let each Bubble bring its own colours.

```go
type styles struct {
	text, muted, heading, selected, errorText lipgloss.Style
	border, borderFocus                       lipgloss.Style
}

func newStyles(isDark bool) styles {
	ld := lipgloss.LightDark(isDark)
	accent := ld(lipgloss.Color("#5A3FC0"), lipgloss.Color("#B6A6FF"))
	muted := ld(lipgloss.Color("#6B6B6B"), lipgloss.Color("#9A9A9A"))
	return styles{
		text:        lipgloss.NewStyle(),
		muted:       lipgloss.NewStyle().Foreground(muted),
		heading:     lipgloss.NewStyle().Bold(true),
		selected:    lipgloss.NewStyle().Foreground(accent).Bold(true),
		errorText:   lipgloss.NewStyle().Foreground(lipgloss.Red),
		border:      lipgloss.NewStyle().Border(lipgloss.RoundedBorder()).BorderForeground(muted),
		borderFocus: lipgloss.NewStyle().Border(lipgloss.RoundedBorder()).BorderForeground(accent),
	}
}
```

Both border styles keep the same border so focus changes colour, not geometry. Measure with `lipgloss.Width`,
`lipgloss.Height` or `lipgloss.Size`, which ignore ANSI sequences and count wide glyphs as two cells; account for
`Style.GetHorizontalFrameSize()` and `GetVerticalFrameSize()` (border plus padding plus margin) when sizing children.
Compose with `lipgloss.JoinHorizontal`, `JoinVertical` and `Place`.

## Colour: background, profile, downsampling

Lip Gloss v2 removed `AdaptiveColor` from the main package. (`charm.land/lipgloss/v2/compat` still has
`AdaptiveColor` and `CompleteAdaptiveColor`, but it reads global state, is not thread-safe and only knows the
standard streams; do not use it inside a Bubble Tea program.) Detect the background and choose colours explicitly:

```go
func (m model) Init() tea.Cmd {
	return tea.RequestBackgroundColor
}

func (m model) Update(msg tea.Msg) (tea.Model, tea.Cmd) {
	switch msg := msg.(type) {
	case tea.BackgroundColorMsg:
		m.isDark = msg.IsDark()
		m.styles = newStyles(m.isDark)
	case tea.ColorProfileMsg:
		m.profile = msg.Profile
	}
	return m, nil
}
```

v2.3.0 does not query the background on its own (despite the `lipgloss.LightDark` doc comment); the query is sent only
when a command returns `tea.RequestBackgroundColor`. Pick a sensible default (dark is common) until the reply
arrives, and expect no reply when input is disabled.

Bubble Tea detects the colour profile at start, sends `tea.ColorProfileMsg`, and downsamples every colour in the view
to that profile, so a true-colour hex becomes the nearest 256- or 16-colour value automatically. The detection
(`colorprofile`) honours `NO_COLOR`. Downsampling picks the nearest colour, which may collapse two roles into one
16-colour slot; when roles must stay distinct, choose each tier explicitly:

```go
func warningColor(p colorprofile.Profile) color.Color {
	complete := lipgloss.Complete(p)
	return complete(lipgloss.Yellow, lipgloss.Color("214"), lipgloss.Color("#F5A623"))
}
```

The arguments are the ANSI 16-colour, ANSI 256-colour and true-colour choices.

## Overlays with Canvas and Layer

Lip Gloss v2 composes layers with z-order into a cell buffer, which replaces string surgery for modals and popovers:

```go
func overlay(base, dialog string, width, height int) string {
	x := max((width-lipgloss.Width(dialog))/2, 0)
	y := max((height-lipgloss.Height(dialog))/2, 0)
	comp := lipgloss.NewCompositor(
		lipgloss.NewLayer(base),
		lipgloss.NewLayer(dialog).X(x).Y(y).Z(1).ID("dialog"),
	)
	return comp.Render()
}
```

`Compositor.Hit(x, y)` returns the topmost layer at a cell, with its ID, which suits `OnMouse` hit-testing on
overlays. `lipgloss.NewCanvas(w, h).Compose(layer)` draws onto a fixed-size buffer when you need cell access.

Overlay behaviour (one blocking layer, keys routed to it first, focus restored on close) is in
[terminal design](../terminal.md#feedback-and-overlays).
