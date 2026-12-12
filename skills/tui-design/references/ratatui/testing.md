# Testing Ratatui applications

Which layer proves which contract, with Ratatui-specific mechanics. Use `jacoelho:testing` for test-quality
criteria. Checked against Ratatui 0.30.2 (`TestBackend` in `ratatui-core` 0.1.2).

## Contents

- [Pick the narrowest layer](#pick-the-narrowest-layer)
- [State and key routing](#state-and-key-routing)
- [Widgets and views](#widgets-and-views)
- [Lifecycle](#lifecycle)
- [Background work](#background-work)
- [Repository checks](#repository-checks)

## Pick the narrowest layer

| Contract | Test |
| --- | --- |
| State transition | Pure unit test on `App::update` |
| Key and chord routing | Key sequences through the real resolver with a fake monotonic clock |
| Custom widget output | Render into `Buffer::empty(area)` |
| Screen composition | `Terminal<TestBackend>` through the production render function |
| Larger stable composition | Snapshot of the whole buffer (for example with `insta`) |
| Mode setup and restoration | Injected mode adapter with failure after each step |
| Real terminal behaviour | Small PTY smoke test |

Do not make every behaviour a full-screen snapshot.

## State and key routing

Cover empty, one-item and populated collections at their edges, deleting or filtering the selected item, mode and
focus changes, overlays, every outcome the app can represent, and stale-result rejection. For chords, cover completion
before the deadline, timeout, mismatch and its replay policy, a binding that is also a prefix, context change while
pending, repeat events and binding reload, all with a fake clock rather than sleeps.

## Widgets and views

```rust
use ratatui::Terminal;
use ratatui::backend::TestBackend;
use ratatui::buffer::Buffer;
use ratatui::layout::Rect;
use ratatui::widgets::{Paragraph, Widget};

fn status_line(count: usize) -> Paragraph<'static> {
    Paragraph::new(format!("{count} unread"))
}

#[test]
fn status_line_renders_count() {
    let area = Rect::new(0, 0, 10, 1);
    let mut buf = Buffer::empty(area);
    status_line(3).render(area, &mut buf);
    assert_eq!(buf, Buffer::with_lines(["3 unread  "]));
}

#[test]
fn screen_shows_status_at_minimum_size() {
    let mut terminal = Terminal::new(TestBackend::new(10, 2)).unwrap();
    terminal
        .draw(|frame| frame.render_widget(status_line(3), frame.area()))
        .unwrap();
    terminal
        .backend()
        .assert_buffer_lines(["3 unread  ", "          "]);
}
```

`Buffer::with_lines` builds an expected buffer with default styles, so `assert_eq!` also compares styles; text
snapshots of a buffer do not. Assert styled cells explicitly where colour or modifiers are the contract. Render at the
minimum supported size, one cell below, at and above each breakpoint, and after content shrinks (stale cells). For
large collections, render a model far larger than the viewport and assert the rows materialised.

## Lifecycle

Put terminal-mode calls behind the smallest adapter that lets a test fail each setup step, then check every enabled
mode is undone independently. Cover normal return, application error, panic restoration where the helper supports it,
partial initialisation, retry after a failed init when hook ownership matters, repeated cleanup, a cleanup step
failing before later ones, resize, and direct backend writes followed by `Terminal::clear`. Only a PTY test proves
raw-mode and alternate-screen restoration and cursor visibility; keep it small and gated. Test signal disposition and
suspension only in an isolated child process, never in the test runner.

## Background work

Test bounds, overload policy and shutdown as a state machine with controllable fakes and bounded channels, not thread
timing. With Tokio, `#[tokio::test(start_paused = true)]` makes timers deterministic. Show that progress stays
coalesced while control and completions get through under saturation, that terminal-first shutdown restores while
queues are full and a worker holds a lock, and that a recoverable worker panic becomes a typed failure without
touching terminal modes.

## Repository checks

Use the repository's commands when they exist; a common set is `cargo fmt --all -- --check`,
`cargo clippy --workspace --all-targets -- -D warnings`, `cargo test --workspace --all-targets` and
`cargo test --workspace --doc`, because `--all-targets` skips doctests. Do not add feature combinations or targets the
repository does not support.
