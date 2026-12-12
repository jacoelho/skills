# Bubble Tea v2 lifecycle

Program ownership, declarative terminal state in `tea.View`, output while running, foreground child processes,
shutdown, signals and suspend. Checked against `charm.land/bubbletea/v2` v2.3.0 source.

## Contents

- [One Program owns the terminal](#one-program-owns-the-terminal)
- [Declare terminal state in every View](#declare-terminal-state-in-every-view)
- [Output while running](#output-while-running)
- [Foreground child processes](#foreground-child-processes)
- [Shutdown order](#shutdown-order)
- [Failures, signals and suspend](#failures-signals-and-suspend)
- [Version notes](#version-notes)

## One Program owns the terminal

Create one `tea.Program` per session. Its `Run` owns terminal setup, input, rendering, default signal handling and
restoration. Do not start a second Program for a pane or modal, run a raw-mode loop beside it, or pair
`ReleaseTerminal` and `RestoreTerminal` from unrelated owners.

`main` (or a narrow root adapter) builds the work context, the model, services and any coordinator; calls `Run`; waits for owned work only after `Run` returns; then prints diagnostics:

```go
func run() error {
	workCtx, cancelWork := context.WithCancel(context.Background())
	defer cancelWork()

	coord := newCoordinator(workCtx)
	p := tea.NewProgram(newModel(coord))
	_, runErr := p.Run()

	cancelWork()
	waitErr := coord.Wait(5 * time.Second)
	return errors.Join(runErr, waitErr)
}
```

The default signal handler turns SIGINT into `tea.ErrInterrupted` from `Run` and SIGTERM into a graceful quit, so
`run` needs no `signal.NotifyContext` of its own. Pass `tea.WithContext` only for an outside cancellation source;
its cancellation makes `Run` return an error wrapping `tea.ErrProgramKilled`. An internal graceful quit cancels the
work context and returns `tea.Quit` instead, so it is not reported as a kill.

## Declare terminal state in every View

Terminal modes are fields of `tea.View`, not commands or program options as in v1: `AltScreen`, `MouseMode`,
`ReportFocus`, `DisableBracketedPasteMode`, `KeyboardEnhancements`, `Cursor`, `ForegroundColor`,
`BackgroundColor`, `WindowTitle`, `ProgressBar`, `OnMouse`, and since v2.1 to v2.3 `ProgramStatus`,
`ProgramResume` and `Images`.

A loading, error, below-minimum or modal branch that returns a fresh `tea.NewView` silently turns off modes the
normal branch set. Build content first and apply shared fields once:

```go
func (m model) View() tea.View {
	var content string
	switch {
	case m.width == 0:
		content = "Starting…"
	case m.err != nil:
		content = m.errorView()
	default:
		content = m.mainView()
	}
	v := tea.NewView(content)
	v.AltScreen = true
	v.MouseMode = tea.MouseModeCellMotion
	v.WindowTitle = "inbox"
	if m.editing {
		v.Cursor = tea.NewCursor(m.cursorX, m.cursorY)
	}
	return v
}
```

Set a cursor only for a real editing owner, from the same composition used for the content.

`ProgramStatus` (OSC 7501) and `ProgramResume` (OSC 7577) are not cleared on exit. Report a done, error or idle
status in the final view rather than leaving "working" behind, and leave `ProgramResume` nil in the last view when the
user quits so the terminal does not bring the program back. Both are ignored by terminals that do not support them;
`tea.EnvMsg` carries `OSC7577_TOKEN` when resume is supported.

## Output while running

While `Run` is active, nothing else writes to the terminal: no `fmt.Print*`, no logger pointed at stdout or stderr,
no background child inheriting the standard streams. Log to a file with `tea.LogToFile`, or show diagnostics in the
model.

`tea.Println` and `tea.Printf` insert persistent lines above an inline (non-alt-screen) program and print nothing in
alt-screen mode. Use them only when persistent inline output is the product behaviour. `tea.Raw` writes escape
sequences directly; use it only for a terminal protocol the framework does not cover.

## Foreground child processes

`tea.ExecProcess` hands the terminal to an interactive child such as an editor or shell and resumes afterwards. The
callback's message reports the child's error:

```go
type editorFinishedMsg struct{ err error }

func openEditor(path string) tea.Cmd {
	c := exec.Command(os.Getenv("EDITOR"), path)
	return tea.ExecProcess(c, func(err error) tea.Msg { return editorFinishedMsg{err: err} })
}
```

While the child runs, the event loop is blocked inside the child's `Run` (v2.3.0 `exec.go`): `Program.Quit` is not
processed and cancelling the Program context does not make `Run` return until the child exits. If outside shutdown
must stop the child, build it with `exec.CommandContext` on the application context. Do not call `Program.Kill`
while an `ExecProcess` child is active: `Kill` restores the terminal concurrently, then the child's exit path calls
`RestoreTerminal` and re-enters raw mode, which v2.3.0 does not guard against.

Do not use `ExecProcess` for background, captured or concurrent processes; those belong to a command or coordinator
with captured streams (see [operations and subprocesses](../operation.md)).

## Shutdown order

The controls differ:

- `tea.Quit` from `Update` quits from inside, with a final render.
- `WithContext` is the outside cancellation that is safe even if it races program start.
- `Program.Quit` is a no-op before `Run` has started (v2.1.2 and later) and sends a quit message afterwards.
- `Program.Kill` stops immediately without a final render. Since v2.1.2 it waits for `Run` to finish initialising
  before shutting down; a `Kill` before `Run` cancels the program context and `Run` then returns `ErrProgramKilled`.

None of them stops or joins ordinary command goroutines or child processes. With owned background work:

1. In the shutdown branch of `Update`, call the coordinator's non-blocking, idempotent cancel, then return `tea.Quit`.
   Do not batch cancel and quit and assume ordering.
2. Let `Run` return; that completes Bubble Tea's restoration attempt.
3. Only then wait for workers with a deadline, escalate child termination, and reap.
4. Print diagnostics and return the exit status.

Never block `Update`, `View` or the active terminal on a worker mutex, a full channel, an acknowledgement, a join or
`cmd.Wait`.

## Failures, signals and suspend

Bubble Tea catches panics by default, restores the terminal, and prints the stack; `tea.WithoutCatchPanics` removes
that. Since v2.1.2 it also restores after panics in `Batch` and `Sequence` commands and on `Run` error paths. It
cannot restore after `os.Exit`, an abort, or uncatchable termination, so return errors to `main` instead of calling
`os.Exit` below it.

Restoration errors are discarded in the shutdown path (`_ = p.restoreTerminalState()`); `Run` returning proves
the attempt finished, not that it succeeded. Only a PTY test can show the terminal was restored.

Bubble Tea installs signal handling by default. If the application must own signals, set `tea.WithoutSignalHandler`,
register with `os/signal` once in the root adapter, and turn notifications into a typed shutdown message. In raw mode
Ctrl+C arrives as a `tea.KeyPressMsg`, not as `SIGINT`.

For suspend, return `tea.Suspend` and handle `tea.ResumeMsg`. On resume, treat the current size as new input and
return a view with the same mode fields as every other branch.

## Version notes

Minimum versions for behaviour this skill relies on:

- v2.1.1: implausible terminal size reports are ignored (GHSA-qc58-pfg9-7pph).
- v2.1.2: `Program.Quit` is a no-op before start, `Kill` waits for initialisation, the terminal is restored after
  `Batch`/`Sequence` panics and `Run` errors, and `Run` can be called again after exit.
- v2.1.3: the renderer no longer panics on escape sequences with more than 32 parameters, so use it as the floor for
  any program that renders text it does not control (logs, file contents, chat or model output); `Run` returns write
  errors.
- v2.2.0: `ProgramResume`. v2.3.0: `Images`, changed-row redraws, `GOOS=js` and `wasip1` builds.
