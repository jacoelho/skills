# Testing Bubble Tea v2 programs

Which layer proves which contract, with Bubble Tea-specific mechanics. Use `jacoelho:testing` for test-quality
criteria. Checked against `charm.land/bubbletea/v2` v2.3.0 and `github.com/charmbracelet/x/exp/teatest/v2`.

## Contents

- [Pick the narrowest layer](#pick-the-narrowest-layer)
- [Update and key routing](#update-and-key-routing)
- [Commands](#commands)
- [Views](#views)
- [Whole-program tests with teatest](#whole-program-tests-with-teatest)
- [Lifecycle and PTY](#lifecycle-and-pty)
- [Repository checks](#repository-checks)

## Pick the narrowest layer

| Contract | Test |
| --- | --- |
| State transition | Call root `Update` with a typed message |
| Key and focus routing | Matrix of (key, modal, focus, view) through root `Update` |
| One command's result | Call the `tea.Cmd` directly and feed its message to `Update` |
| Composition and terminal fields | Call `View` at a fixed size; inspect `Content` and fields |
| Program integration | `teatest` with a fixed terminal size |
| Real terminal, signals, `ExecProcess` | PTY child-process test |

Do not make every transition a whole-program test, and do not make one large golden file the only oracle.

## Update and key routing

```go
func TestDownMovesCursor(t *testing.T) {
	m := model{items: []string{"a", "b"}}
	next, _ := m.Update(tea.WindowSizeMsg{Width: 80, Height: 24})
	next, _ = next.Update(tea.KeyPressMsg{Code: 'j', Text: "j"})
	if got := next.(model).cursor; got != 1 {
		t.Fatalf("cursor = %d, want 1", got)
	}
}
```

`tea.KeyPressMsg` is a `tea.Key` struct: set `Code` and, for printable keys, `Text`; special keys use constants
such as `tea.KeyEnter` and modifiers go in `Mod` (`tea.ModCtrl`). Do not build v1 `tea.KeyMsg` fixtures.

Cover each key in each mode and focus context, including text input, reserved global keys and keys the focused child
ignores, and assert one owner acts. When a view uses `OnMouse`, assert a click acts once even though the raw mouse
message also reaches `Update`. Render the initial model before any `WindowSizeMsg`.

## Commands

Build the command with a fake service and a controlled context, call it, then feed the message back:

```go
func TestLoadCommandAppliesResult(t *testing.T) {
	fake := func(context.Context, Request) ([]string, error) { return []string{"x"}, nil }
	cmd := loadCmd(t.Context(), fake, Request{}, 1)
	msg := cmd()
	next, _ := model{loadGeneration: 1, loading: true}.Update(msg)
	if got := next.(model).items; len(got) != 1 {
		t.Fatalf("items = %v", got)
	}
}
```

Test `Batch` and `Sequence` members individually. Use controlled channels and contexts, not sleeps, for streams,
cancellation, stale results and coordinator saturation; give each potentially blocking test a deadline that fails it
rather than orders it. `testing/synctest` (stable since Go 1.25) fits code whose goroutines and timers all live inside
the test bubble. Run `go test -race` on packages with concurrent ownership; it does not detect leaks or retention.

## Views

Call `View` at exact sizes and assert both `Content` and terminal fields. Check that every early-return branch keeps
`AltScreen`, mouse mode and cursor consistent, and render one cell below, at and above each breakpoint. Content
contains ANSI sequences; strip them with `ansi.Strip` from `github.com/charmbracelet/x/ansi` for text assertions and
assert styles separately only where style is the contract.

## Whole-program tests with teatest

`teatest` v2 lives at `github.com/charmbracelet/x/exp/teatest/v2` and is experimental: it has no tagged releases, so
`go get` resolves a pseudo-version. Use it when program integration is the contract:

```go
import (
	"testing"
	"time"

	tea "charm.land/bubbletea/v2"
	"github.com/charmbracelet/x/exp/teatest/v2"
)

func TestQuitFromProgram(t *testing.T) {
	tm := teatest.NewTestModel(t, model{items: []string{"a"}}, teatest.WithInitialTermSize(80, 24))
	tm.Send(tea.KeyPressMsg{Code: 'q', Text: "q"})
	tm.WaitFinished(t, teatest.WithFinalTimeout(time.Second))
	if got := tm.FinalModel(t).(model); got.cursor != 0 {
		t.Fatalf("cursor = %d", got.cursor)
	}
}
```

`teatest.RequireEqualOutput` compares against golden files under `testdata` and rewrites them with `-update`;
review regenerated output instead of accepting it.

## Lifecycle and PTY

Pure tests prove what `View` declares. Only a PTY child process proves raw-mode and alternate-screen restoration,
signal handling, suspend and resume, `ExecProcess` hand-off, and that background children cannot write to the
terminal. Gate PTY tests to supported environments, bound them with deadlines, and never change the test runner's own
terminal or signal disposition. Since Bubble Tea discards the restoration error, a PTY is the only evidence that
restoration succeeded.

## Repository checks

Use the repository's commands when they exist; a common Go set is `gofmt -l .`, `go vet ./...`, `go test ./...`
and `go test -race ./...`.
