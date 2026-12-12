# Operations and subprocesses

Framework-neutral rules for background work whose accounting users can see, and for child processes. Read this only
when the TUI exposes queued or running state, cancellation, supersession, shared execution, or external writes, or when
it runs subprocesses. Executor choice and basic queue policy stay in each framework's background-work reference.

## Contents

- [When this applies](#when-this-applies)
- [Terms](#terms)
- [Admission](#admission)
- [Completion](#completion)
- [External writes](#external-writes)
- [Subprocesses](#subprocesses)
- [Shutdown](#shutdown)
- [What to test](#what-to-test)

## When this applies

A one-shot load whose result is shown or dropped needs none of this: give it an owned input, a context or cancellation
handle, a generation to fence stale results, and a bounded shutdown path. Add the protocol below only for the parts
the product actually exposes.

## Terms

- **Accepted operation**: admission has committed; the application now owes exactly one completion outcome.
- **Completion outcome**: the one typed result (success, failure, cancelled, superseded, unknown) that resolves it.
- **Retained resource**: an input, result, permit or handle that stays charged to a budget until released.
- **Quiescence**: the owner has proved no task, callback, child or descendant it started can still mutate or commit.
- **Unresolved attempt**: an external write whose commit state is not yet known; it blocks retry.

## Admission

One owner defines the moment an operation becomes accepted:

1. reserve queue slot and budget without blocking the foreground;
2. register the operation before any result can arrive;
3. hand the work over; a successful hand-over commits acceptance;
4. on failure before the hand-over, remove the registration, release reservations and return a typed rejection with
   the unchanged request;
5. on failure after it, the operation stays accepted and resolves through the normal completion path.

Coalesce and deduplicate before acceptance. Once accepted, replacement yields a `Superseded` outcome for the old
operation. When several callers share one execution, track each caller's interest, resolve each caller once, and cancel
the shared execution only when no caller remains. Cancel a queued item by removing it (or leaving a tombstone),
resolving it once and releasing its resources; recheck cancellation after dequeue and before any irreversible step.

## Completion

Reserve capacity for completions, or let the owner synthesize the outcome from join, panic, cancellation or channel
closure. Never turn a completion's blocking send into a non-blocking send that can drop it. For every outcome:

- update operation accounting and release retained resources;
- record external commit or ambiguity facts even when the model generation has moved on;
- fence only the application of stale, duplicate or post-cancellation payload to the current view.

A synthesized `Cancelled` requires proved quiescence; if commit capability might remain, the outcome is `Unknown`.
A late physical completion after a synthesized outcome releases execution resources only and never produces a second
outcome. A recoverable panic becomes a correlated failure outcome, and the runner either keeps its capacity or reports
that it failed.

## External writes

Keep attempt state outside replaceable result traffic. One owner linearises cancellation against a
`PreCommit -> Committing` transition: cancellation yields `Cancelled` only while still pre-commit; after the
transition, the result is committed or unknown, never "failed before commit". Keep retry blocked until idempotency or
reconciliation resolves an unknown, and do not evict unresolved attempts to reclaim budget; when that capacity is full,
pause or reject new writes. If an equivalent request could be sent again after a restart, persist its identity and
in-flight state before dispatch, or use a server-side idempotency key.

## Subprocesses

- Set up containment and pipes at spawn: a process group or session on Unix, a job object on Windows.
- Capture or redirect stdin, stdout and stderr. A background child never inherits the interactive terminal; hand the
  terminal over only through the framework's foreground mechanism (`tea.ExecProcess` in Bubble Tea, a restore,
  run and `Terminal::clear` cycle in Ratatui).
- Read stdout and stderr concurrently with cancellable reads. Bound retained output; past the cap, discard or spool
  rather than stop reading, or the child blocks on a full pipe.
- To stop: close owned input, signal the group, escalate after a deadline, and always reap the direct child. At the
  shutdown deadline close local read ends instead of waiting for EOF from an escaped descendant.
- Document descendants that can escape containment; do not promise whole-tree reaping without a supervisor.

## Shutdown

Before restoring the terminal, do only owner-local, non-blocking steps: stop admission, request cancellation, start
subprocess termination. Restore the terminal. Then drain outcomes, wait through bounded grace periods, escalate, join
and reap, resolving one outcome per accepted operation. An unresolved external write may pass to a surviving owner only
after that owner confirms the hand-off. Do not report a graceful exit while unsafe or unbounded work still runs.

## What to test

Use deterministic barriers and fault injection, not timing:

- registration precedes an immediate completion; failure before hand-over leaves no trace and returns the request;
- every accepted operation reaches exactly one outcome under success, failure, cancellation, panic, stale generation,
  duplicate delivery, channel closure and shutdown;
- overload policies hold under saturation, and the oldest required item is not starved;
- a cancellation racing a commit yields `Cancelled` only before the commit, otherwise committed or unknown, and an
  unknown blocks an equivalent retry, including across restart where the product promises it;
- root-task completion cannot report quiescence while a descendant can still act;
- subprocess output past the cap keeps being drained, and termination escalates and reaps within the deadline.
