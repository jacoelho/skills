# Bubble Tea v2 background work

Commands, `Batch` and `Sequence`, ticks, stream receives, coordinators and cancellation. Checked against
`charm.land/bubbletea/v2` v2.3.0 source. For accepted-operation accounting and subprocesses, read
[operations and subprocesses](../operation.md).

## Contents

- [What the runtime does](#what-the-runtime-does)
- [One-shot commands](#one-shot-commands)
- [Batch and Sequence](#batch-and-sequence)
- [Ticks and streams](#ticks-and-streams)
- [When to add a coordinator](#when-to-add-a-coordinator)
- [Cancellation scopes](#cancellation-scopes)

## What the runtime does

Each command returned from `Update` runs in its own goroutine, and the result is sent back to the event loop. The
runtime does not wait for or cancel these goroutines at shutdown (`handleCommands` in `tea.go` says so); a command
that never returns leaks until the process exits. `tea.Quit`, `Program.Quit`, `Program.Kill` and `WithContext`
stop the program, not your commands. The command returned by `View.OnMouse` is the exception: it is evaluated on the
event loop (see [architecture](architecture.md#mouse-input)).

## One-shot commands

```go
type loadFunc func(context.Context, Request) ([]string, error)

func loadCmd(ctx context.Context, load loadFunc, req Request, gen uint64) tea.Cmd {
	return func() tea.Msg {
		items, err := load(ctx, req)
		return loadFinishedMsg{generation: gen, items: items, err: err}
	}
}
```

The command gets an owned request, a context and only the operation it needs (pass a method value such as
`svc.Load`), and returns one typed message for success, cancellation or failure. Do
not start another goroutine inside a command to make it asynchronous; it already is. Do not use a command only to
deliver a message `Update` could handle directly.

## Batch and Sequence

`tea.Batch` starts one goroutine per non-nil command with no result ordering. Use it for a small fixed set, never for
a slice sized by user data, directory entries or results; that is unbounded goroutine fan-out. Data-sized work goes to
a bounded coordinator.

`tea.Sequence` runs commands one at a time in order. It orders execution only: other messages are handled between its
results, and it adds no cancellation. Use explicit state and correlated messages for guarded multi-step workflows.

## Ticks and streams

`tea.Tick` and `tea.Every` produce one message. Re-arm from `Update` only while the owner is active. Their timer
is created when `Tick` is called and has no cancellation path, so keep intervals short and fence the message by
generation; when prompt cancellation matters, select on a timer and a context yourself. Do not run an unconditional
high-frequency tick for a screen with no visible deadline.

A stream from an owned producer is received one message per command:

```go
func waitEvent(ctx context.Context, events <-chan Event) tea.Cmd {
	return func() tea.Msg {
		select {
		case <-ctx.Done():
			return streamStoppedMsg{err: context.Cause(ctx)}
		case ev, ok := <-events:
			if !ok {
				return streamClosedMsg{}
			}
			return streamEventMsg{event: ev}
		}
	}
}
```

Re-arm `waitEvent` after `streamEventMsg` only while the stream is active; on closed or stopped, mark it terminal.
A closed channel is not an endless source of zero values. Coalesce replaceable progress before it reaches `Update`.

`Program.Send` is for an external owner that cannot return commands. It blocks until the program starts and is a
no-op after it ends. It is not a queue, a cancellation mechanism, or a join handle for application work.

## When to add a coordinator

A serial re-armed tick or receive stays a one-shot command. Add one application-owned bounded coordinator when work
needs a long-lived producer, overlapping or continuously admitted requests, admission or backpressure, retained
subprocess handles with escalation, an exclusive resource, or a join before exit. The coordinator owns workers, queue
capacity, child handles and joins; it accepts concrete requests and emits typed outcomes; it never touches the model.
Bridge its outcomes into `Update` with a cancellable receive command like `waitEvent`.

Never block `Update` waiting for queue capacity. Admission either succeeds, rejects with a typed message, or
coalesces. `WithFPS` caps renderer frames (default 60, max 120); it bounds none of `Update` calls, command
goroutines, `Send` callers or `View` construction, so it is not backpressure.

## Cancellation scopes

The `Model` interface takes no context, so the root adapter holds two program-lifetime contexts with separate cancel
functions:

- the Program context, passed to `WithContext`, for outside cancellation;
- the work context, from which each operation derives its own context.

Pass `ctx` as the first argument into services and command closures. Keep an operation's cancel function only while
it is active, call it on completion, supersession and shutdown, and fence late results by generation. Do not store
contexts in services, children or domain types.

A graceful internal quit cancels the work context and returns `tea.Quit`; cancelling the Program context instead turns
it into a kill (`ErrProgramKilled`). Outside cancellation cancels both, directly or through a shared parent.
Shutdown waits come after `Run` returns; see [lifecycle](lifecycle.md#shutdown-order).
