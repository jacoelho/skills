# Ratatui terminal lifecycle

Backend choice, setup and restoration, event-loop wakeups, resize, direct backend access, signals, suspension and
shutdown. Checked against Ratatui 0.30.2 source (`src/init.rs`) with Crossterm 0.29.

## Contents

- [Backend and features](#backend-and-features)
- [Lifecycle helpers](#lifecycle-helpers)
- [Panic hooks](#panic-hooks)
- [Own every enabled mode](#own-every-enabled-mode)
- [Event-loop wakeups](#event-loop-wakeups)
- [Resize and direct backend access](#resize-and-direct-backend-access)
- [Signals and suspension](#signals-and-suspension)
- [Shutdown order](#shutdown-order)

## Backend and features

Ratatui 0.30 splits into `ratatui-core`, `ratatui-widgets` and one crate per backend; applications normally
depend on `ratatui` and one backend feature. The default `crossterm` feature uses `ratatui-crossterm`, whose
default is Crossterm 0.29; `crossterm_0_28` and `crossterm_0_29` pin the version explicitly. 0.30.2 adds a
`termina` backend feature beside `termion` and `termwiz`. To swap backends, set `default-features = false` and
re-enable the backend and every non-backend feature the repository already needs. A renderer-only library needs no
backend.

Use Ratatui's re-export (`ratatui::crossterm`) or a direct `crossterm` dependency of the same version, and
check `cargo tree -i crossterm` shows one version: two versions mean two event queues and two raw-mode states.

```toml
[dependencies]
ratatui = { version = "0.30.2", features = ["crossterm_0_29"] }
crossterm = { version = "0.29", features = ["event-stream"] }
tokio = { version = "1", features = ["macros", "rt-multi-thread", "sync", "time"] }
futures = "0.3"
```

The `crossterm`, `tokio` and `futures` lines are needed only for the async loop below.

## Lifecycle helpers

The crate-root helpers require a Crossterm backend feature.

| API | Use | Limits |
| --- | --- | --- |
| `ratatui::run` | Ordinary full-screen application | Calls `init` and `restore`; does not own modes the closure enables |
| `init` / `restore` | Explicit setup and teardown | `init` panics on failure; `restore` prints its error to stderr |
| `try_init` / `try_restore` | Caller handles errors | `try_restore` stops after its first error |
| `init_with_options` (and `try_`) | Inline or fixed viewport | Raw mode only, no alternate screen; its hook and `restore` still emit `LeaveAlternateScreen` |
| `Terminal::new` / `with_options` | Other backends, embedding, custom lifecycle | The application owns all setup and cleanup |

`try_restore` runs `disable_raw_mode` and then `LeaveAlternateScreen`, returning at the first error, so a failed
raw-mode reset leaves the alternate screen active. None of these recover after `process::exit`, abort,
`panic = "abort"` or an uncaught fatal signal; do not promise it.

## Panic hooks

Every `init*` call takes the current panic hook and installs one that restores and then calls it, before fallible
setup, and never hands the old hook back. Consequences:

- calling `init*` again (on resume, on retry after a failed `try_init`) stacks another hook;
- the hook runs for panics on every thread, before `catch_unwind`, so a recoverable worker panic restores the
  terminal under a still-running UI.

When worker panics are recoverable, or the TUI is embedded in another terminal owner, skip `init*`: own the modes
with a guard (below), install one compositional hook before threads start that restores only while the terminal is
active, and print fatal diagnostics after restoration. Call `Terminal::clear` before rendering resumes if hook output
reached the screen.

## Own every enabled mode

One owner records each mode it enabled (raw mode, alternate screen, cursor visibility, mouse capture, bracketed paste,
focus reporting, keyboard enhancement flags, title) and undoes each independently, keeping the first error:

```rust
use std::io::{self, Write, stdout};

use ratatui::crossterm::{
    cursor::Show,
    event::{DisableMouseCapture, EnableMouseCapture},
    execute,
    terminal::{EnterAlternateScreen, LeaveAlternateScreen, disable_raw_mode, enable_raw_mode},
};

#[derive(Default)]
struct TerminalGuard {
    raw: bool,
    alternate: bool,
    mouse: bool,
}

impl TerminalGuard {
    fn enter() -> io::Result<Self> {
        let mut guard = TerminalGuard::default();
        enable_raw_mode()?;
        guard.raw = true;
        execute!(stdout(), EnterAlternateScreen)?;
        guard.alternate = true;
        execute!(stdout(), EnableMouseCapture)?;
        guard.mouse = true;
        Ok(guard)
    }

    fn restore(&mut self) -> io::Result<()> {
        let mut first = None;
        let mut keep = |r: io::Result<()>| {
            if let Err(e) = r {
                first.get_or_insert(e);
            }
        };
        if std::mem::take(&mut self.mouse) {
            keep(execute!(stdout(), DisableMouseCapture));
        }
        keep(execute!(stdout(), Show));
        if std::mem::take(&mut self.raw) {
            keep(disable_raw_mode());
        }
        if std::mem::take(&mut self.alternate) {
            keep(execute!(stdout(), LeaveAlternateScreen));
        }
        keep(stdout().flush());
        first.map_or(Ok(()), Err)
    }
}

impl Drop for TerminalGuard {
    fn drop(&mut self) {
        let _ = self.restore();
    }
}
```

`enter` returns early on failure, and dropping the partly built guard undoes only what succeeded. Call `restore`
explicitly on the normal path to report its error; `Drop` covers unwinding and has nowhere to report. With
`ratatui::run`, wrap any extra mode the closure enables in a guard like this, since `restore` does not know it.

## Event-loop wakeups

Blocking `event::read()` is right only when terminal input is the only source: no workers, timers, chord deadlines,
cancellation or notifications. Otherwise use `event::poll(timeout)` with a timeout derived from the next deadline
(it wakes for input or timeout, not channels), or `EventStream` in the async runtime's selector:

```rust
use std::time::Duration;

use futures::StreamExt;
use ratatui::DefaultTerminal;
use ratatui::crossterm::event::{Event, EventStream, KeyCode, KeyEventKind};
use tokio::sync::mpsc;

enum WorkerMsg {
    Progress(u8),
    Done,
}

async fn run(
    terminal: &mut DefaultTerminal,
    mut results: mpsc::Receiver<WorkerMsg>,
) -> std::io::Result<()> {
    let mut events = EventStream::new();
    let mut tick = tokio::time::interval(Duration::from_millis(250));
    let mut progress = 0u8;
    loop {
        terminal.draw(|frame| {
            frame.render_widget(format!("progress {progress}%"), frame.area());
        })?;
        tokio::select! {
            maybe = events.next() => match maybe {
                Some(Ok(Event::Key(key))) if key.kind == KeyEventKind::Press && key.code == KeyCode::Char('q') => break,
                Some(Ok(_)) => {}
                Some(Err(e)) => return Err(e),
                None => break,
            },
            Some(msg) = results.recv() => match msg {
                WorkerMsg::Progress(p) => progress = p,
                WorkerMsg::Done => break,
            },
            _ = tick.tick() => {}
        }
    }
    Ok(())
}

#[tokio::main]
async fn main() -> std::io::Result<()> {
    let (_tx, rx) = mpsc::channel(16);
    let mut terminal = ratatui::init();
    let result = run(&mut terminal, rx).await;
    ratatui::restore();
    result
}
```

`EventStream` needs the `event-stream` feature on the same Crossterm the backend uses. Use exactly one acquisition
strategy: never `read` or `poll` from two threads, or alongside `EventStream`. Draw only when something visible
changed or a deadline elapsed; drop the interval when nothing on screen is periodic. In raw mode Ctrl+C arrives as a
key event, not `SIGINT`; decide per mode whether it edits, cancels or quits.

## Resize and direct backend access

Treat a resize event as a reason to draw. Derive layout from `Frame::area` on every draw and rebuild hit regions
from the same layout; full-screen and inline viewports re-check the size inside `draw`, fixed viewports keep their
rectangle until resized. Clamp selection and scroll in transition logic when capacity changes.

Ratatui diffs its two internal buffers and cannot see cells written directly to the backend. After direct output, a
subprocess hand-off or suspension, call `Terminal::clear` before the next draw; a complete draw alone does not
repair it. Place editor cursors with `Frame::set_cursor_position`, not raw backend cursor calls.

## Signals and suspension

Handle signals only when the product needs it or the code already does. Use a high-level owner such as
`signal_hook::iterator::Signals` or `tokio::signal::unix::signal`, register once early (before threads, if the
library requires), and turn deliveries into typed messages. Nothing runs inside a raw handler except the library's
async-signal-safe part. Streams coalesce repeats, so second-signal escalation is best effort unless you use the
library's conditional-shutdown primitive. Dropping a stream does not restore the default disposition.

To suspend on Ctrl+Z (Unix): stop drawing, restore every owned mode, stop the process with a primitive that
preserves your signal registration (for example `signal_hook::low_level::emulate_default_handler(SIGTSTP)`), then on
resume re-enable the same modes as one fallible transaction, query the size, invalidate caches and hit regions, call
`Terminal::clear` and draw. Reuse the existing `Terminal` and do not call `init*` on resume (see
[panic hooks](#panic-hooks)). If a resume step fails, undo the steps that succeeded and return through the outer
restore path.

## Shutdown order

Route quit, cancellation and handled signals through one idempotent shutdown owner:

1. stop admission and terminal writes, request cancellation, start non-blocking subprocess termination;
2. restore the terminal, without waiting for workers, locks or channel capacity;
3. then drain outcomes, wait through bounded grace periods, escalate, join and reap.

Never wait on a worker or child while the terminal is still in raw mode. The accounting owed after restoration is in
[operations and subprocesses](../operation.md#shutdown).
