# Bubble Tea v2 architecture

Model ownership, `Update` flow, commands and messages, child components, key routing and observable state. Checked
against `charm.land/bubbletea/v2` v2.3.0 and `charm.land/bubbles/v2` v2.2.2. Bubble Tea v1
(`github.com/charmbracelet/bubbletea`) is a different API; do not mix the two.

## Contents

- [The native loop](#the-native-loop)
- [Keep one update boundary](#keep-one-update-boundary)
- [Commands and messages](#commands-and-messages)
- [Child components](#child-components)
- [Route keys once](#route-keys-once)
- [Mouse input](#mouse-input)
- [Observable state](#observable-state)

## The native loop

Bubble Tea already supplies the architecture: a message goes to `Update`, which returns the next model and an
optional command; a command runs off the event loop and returns one message; `View` declares the complete screen.
Do not add a second event bus, a generic effect type over `tea.Cmd`, a component registry, or a custom terminal loop.

A minimal application with one binding table:

```go
package main

import (
	"fmt"
	"os"
	"strings"

	"charm.land/bubbles/v2/key"
	tea "charm.land/bubbletea/v2"
)

type keyMap struct {
	Up, Down, Quit key.Binding
}

var keys = keyMap{
	Up:   key.NewBinding(key.WithKeys("k", "up"), key.WithHelp("↑/k", "up")),
	Down: key.NewBinding(key.WithKeys("j", "down"), key.WithHelp("↓/j", "down")),
	Quit: key.NewBinding(key.WithKeys("q", "ctrl+c"), key.WithHelp("q/ctrl+c", "quit")),
}

type model struct {
	width, height int
	items         []string
	cursor        int
}

func (m model) Init() tea.Cmd { return nil }

func (m model) Update(msg tea.Msg) (tea.Model, tea.Cmd) {
	switch msg := msg.(type) {
	case tea.WindowSizeMsg:
		m.width, m.height = msg.Width, msg.Height
	case tea.KeyPressMsg:
		switch {
		case key.Matches(msg, keys.Quit):
			return m, tea.Quit
		case key.Matches(msg, keys.Up):
			m.cursor = max(m.cursor-1, 0)
		case key.Matches(msg, keys.Down):
			m.cursor = min(m.cursor+1, max(len(m.items)-1, 0))
		}
	}
	return m, nil
}

func (m model) View() tea.View {
	var b strings.Builder
	switch {
	case m.width == 0:
		b.WriteString("Starting…")
	case m.width < 40 || m.height < 10:
		fmt.Fprintf(&b, "Needs at least 40x10, have %dx%d", m.width, m.height)
	default:
		for i, it := range m.items {
			marker := "  "
			if i == m.cursor {
				marker = "> "
			}
			b.WriteString(marker + it + "\n")
		}
	}
	v := tea.NewView(b.String())
	v.AltScreen = true
	return v
}

func main() {
	if _, err := tea.NewProgram(model{items: []string{"one", "two"}}).Run(); err != nil {
		fmt.Fprintln(os.Stderr, err)
		os.Exit(1)
	}
}
```

The unknown-size branch matters: the program can render the initial model before the first `tea.WindowSizeMsg`
arrives, so `View` must not underflow or allocate from zero dimensions. Every branch builds the view through the same
path so terminal fields such as `AltScreen` stay consistent.

## Keep one update boundary

Only the root `Update` changes observable state; child `Update` calls happen inside it. Commands, services and
renderers never mutate the model through captured pointers.

Value receivers are not immutability. Copying the model copies slice, map, pointer, channel and function headers, so
both copies alias the same backing data, and child Bubbles can hold such references too. Pick one style: value models
that replace or copy reference-backed fields before mutating them, or pointer models that mutate only inside
`Update` and never hand the pointer out.

`View` is observational. It builds strings, styles and the `tea.View`; it never repairs state, starts work, or
reads channels.

## Commands and messages

A `tea.Cmd` is `func() tea.Msg`. Give it owned values, immutable snapshots or immutable clients at creation, and a
context when the work can be cancelled. Do not close over the model, a slice or map `Update` may later mutate, or a
temporary child. Mutable payloads in the result message (slices, maps, buffers) belong to `Update` once sent.

Return a concrete outcome type per operation. Add a generation or operation ID only when work can overlap, be cancelled
or be superseded, and drop results whose ID no longer matches:

```go
type loadFinishedMsg struct {
	generation uint64
	items      []string
	err        error
}

func (m model) applyLoad(msg loadFinishedMsg) model {
	if msg.generation != m.loadGeneration {
		return m
	}
	m.loading = false
	m.items, m.err = msg.items, msg.err
	return m
}
```

Distinguish cancelled, unavailable, limited and failed outcomes from empty success. See
[background work](background-work.md) for running commands.

## Child components

Store a concrete Bubble or application component as a field only when it owns disjoint local state and behaviour.
Always keep the returned model and the returned command:

```go
func (m model) updateSearch(msg tea.Msg) (model, tea.Cmd) {
	var cmd tea.Cmd
	m.search, cmd = m.search.Update(msg)
	return m, cmd
}
```

Dropping the command silently breaks cursor blink, spinners, timers and validation. Omit it only when the child's
documented contract uses omission to stop a chain on an inactive child, and test that. Combine commands from several
intentionally targeted children with `tea.Batch`. Do not update every child by default, send one key to several
siblings, or duplicate shared domain data in parent and child.

## Route keys once

Resolve a `tea.KeyPressMsg` in this order: blocking modal, focused editor or child, active view, global actions. The
first owner consumes it; do not hand a key to a focused text input and then also treat it as a shortcut. Express
consumption with control flow, not a bubbling framework.

Use the Bubbles `key` package (or the project's one binding table) for matching, `SetEnabled` for availability,
and `key.Binding.Help` to feed the `help` Bubble, so the help shown and the keys routed cannot drift.

`tea.KeyPressMsg` covers presses and repeats. `msg.Key().IsRepeat` is reported only when the terminal supports the
Kitty keyboard protocol's event types; request it with `View.KeyboardEnhancements.ReportEventTypes` and check
`tea.KeyboardEnhancementsMsg.SupportsEventTypes()`. Handle `tea.KeyReleaseMsg` only when release behaviour is
needed.

## Mouse input

`View.OnMouse` is a hit-testing hook evaluated against the last rendered view. The program calls it on the event-loop
goroutine and then evaluates the returned command on that same goroutine (`go p.Send(cmd())` in v2.3.0 `tea.go`);
only the send is asynchronous. A slow command returned from `OnMouse` therefore blocks all input and rendering. Keep
it to coordinate translation and return a command that immediately yields a typed message; start real work from
`Update` when that message arrives:

```go
type rowClickedMsg struct{ row int }

func (m model) withMouse(v tea.View) tea.View {
	v.MouseMode = tea.MouseModeCellMotion
	top := m.listTop
	v.OnMouse = func(msg tea.MouseMsg) tea.Cmd {
		click, ok := msg.(tea.MouseClickMsg)
		if !ok {
			return nil
		}
		row := click.Mouse().Y - top
		return func() tea.Msg { return rowClickedMsg{row: row} }
	}
	return v
}
```

`OnMouse` does not consume the raw mouse message; it still reaches `Update`. Choose one owner for each action so a
click cannot fire twice: either `OnMouse` translates and `Update` ignores raw clicks there, or you omit `OnMouse`
and hit-test in `Update`.

## Observable state

- Use enums or one struct per mode for mutually exclusive states, not interacting booleans.
- Keep terminal size (unknown until the first size message), active screen, modal, focus owner, selection identity,
  scroll position, operation status and errors in the model.
- Keep stable domain identity separate from a list or table cursor index; reconcile after filter, delete, reload or
  resize.
- Do not store rendered strings that can be derived cheaply, or layout geometry unless pointer hit-testing needs it;
  rebuild it from the dimensions `View` uses.

Keep a small program in `main.go`, `model.go` and `view.go`; split into `keys.go`, `styles.go` and
`work.go` only when those boundaries exist. Services and any coordinator live outside the presentation package.
