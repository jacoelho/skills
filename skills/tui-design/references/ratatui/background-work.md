# Ratatui background work

Executors, admission, result traffic, cancellation and worker shutdown around a Ratatui loop. None of this is a Ratatui
contract: check the repository's runtime and channel documentation. Checked against Tokio 1.x. For accepted-operation
accounting and subprocesses read [operations and subprocesses](../operation.md).

## Contents

- [Single owner](#single-owner)
- [Execution class](#execution-class)
- [Admission](#admission)
- [Result traffic](#result-traffic)
- [Cancellation](#cancellation)
- [Shutdown](#shutdown)

## Single owner

Observable state lives in the foreground update path. Workers get owned inputs, immutable snapshots or shared
immutable dependencies and return typed outcomes; a resource actor may own an external handle but never mutates
`App`. A one-shot worker needs no operation records, reservations or exactly-once machinery unless its contract
exposes them.

## Execution class

| Work | Use |
| --- | --- |
| Immediate transition | Foreground update path |
| Non-blocking I/O with an async runtime | Runtime tasks with a resource-specific limit (`tokio::sync::Semaphore`, `JoinSet`) |
| Non-blocking I/O without a runtime | One bounded I/O owner; add a runtime only when coordination justifies it |
| Blocking or FFI call | `tokio::task::spawn_blocking` or a bounded thread pool |
| Sustained CPU | The existing compute pool (for example `rayon`) or a bounded owned pool |
| Subprocess | One owner of the child and its pipes; see [operations and subprocesses](../operation.md#subprocesses) |
| Exclusive resource | One serialized owner receiving typed commands |

Do not force all classes through one executor. Tokio cannot cancel `spawn_blocking` work once started, and runtime
shutdown waits for it unless you use `shutdown_timeout` or `shutdown_background`; give blocking work cooperative
cancellation or a known completion bound.

## Admission

Each repeated or contended operation needs one overload policy: required work is admitted to a bounded queue or
rejected visibly, latest-wins work replaces pending demand, deduplicated work collapses equivalent demand. The
foreground never waits for capacity:

```rust
use tokio::sync::mpsc::{self, error::TrySendError};

struct Job {
    generation: u64,
    query: String,
}

enum Admission {
    Queued,
    Busy,
    Stopped,
}

fn submit(jobs: &mpsc::Sender<Job>, job: Job) -> Admission {
    match jobs.try_send(job) {
        Ok(()) => Admission::Queued,
        Err(TrySendError::Full(_)) => Admission::Busy,
        Err(TrySendError::Closed(_)) => Admission::Stopped,
    }
}
```

Show `Busy` and `Stopped` in the UI; do not retry silently or fall back to an unbounded queue. A bounded item count
is not a memory bound when items vary in size; bound bytes as well, including peak result construction.

## Result traffic

Do not push every class through one FIFO. Keep quit and cancel independently deliverable, coalesce replaceable
progress, and give completions capacity that progress cannot exhaust:

```rust
use tokio::sync::{mpsc, watch};

async fn worker(progress: watch::Sender<u8>, done: mpsc::Sender<Result<Vec<String>, String>>) {
    for p in (0..=100).step_by(10) {
        let _ = progress.send(p);
        tokio::task::yield_now().await;
    }
    let _ = done.send(Ok(vec!["result".into()])).await;
}
```

A `watch` channel keeps only the latest value, so progress cannot pile up; in the loop, select on
`progress.changed()` beside the completion receiver and `EventStream`. Drain a bounded number of results per loop
turn before checking input again, and never replace a completion's blocking `send` with `try_send` that can drop
it. Where several always-ready sources share capacity, define a finite service gap and enforce it with rotation,
quotas or reserved lanes; bounded queues alone do not prove fairness. Turn a recoverable worker panic
(`JoinError::is_panic`) into a typed failure and show that runner capacity survives.

## Cancellation

Cancellation is a request until the class's acknowledgement arrives: a Tokio task's `JoinHandle` completing (which
says nothing about descendants it spawned or commits it made), cooperative checkpoints for CPU and blocking work, and
termination plus reaping for a subprocess. Keep structured ownership (`JoinSet`,
`tokio_util::sync::CancellationToken` child tokens) so no descendant detaches unnoticed.

## Shutdown

Follow [lifecycle](lifecycle.md#shutdown-order): before restoring the terminal only stop admission, request
cancellation and start subprocess termination, all non-blocking; after restoring, drain, wait through bounded grace
periods, join and reap. At the deadline, terminate isolated processes or detach only work proven unable to touch shared
state or commit externally; never report graceful shutdown while such work is still running.
