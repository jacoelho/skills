---
name: tui-design
description: Design, build, refactor or review terminal user interfaces built with Bubble Tea v2 (Go, `charm.land/bubbletea/v2` with Bubbles and Lip Gloss) or Ratatui (Rust). Covers state ownership and key routing, terminal lifecycle and restoration, layout and visual hierarchy in cells, colour fallback, background work and shutdown, testing, and rendering cost. Use when the target imports one of these frameworks or the user asks to build a TUI with one. Not for web or native app screens (use jacoelho:app-screen-design), plain CLI output, Bubble Tea v1 (`github.com/charmbracelet/bubbletea`), or other TUI frameworks.
argument-hint: "[TUI to build, change or review]"
---

# TUI design

A terminal UI is a grid of cells the user and their terminal partly control: unknown size, palette, font and input
capabilities, and one process that must hand the terminal back intact. Design for that grid first, then express the
design in the framework's own architecture.

## Start

1. Identify the framework and exact versions before recommending any API. Read `go.mod` or `Cargo.toml` and the
   resolved versions (`go list -m all`, `cargo tree`). API names here were checked against Bubble Tea v2.3.0,
   Bubbles v2.2.2, Lip Gloss v2.1.1 and Ratatui 0.30.2 with Crossterm 0.29; translate them through the target's
   versions and do not upgrade dependencies unless asked.
2. Decide whether the target owns the terminal (an application) or only renders into an area it is given (a component
   or widget library). Skip lifecycle, process and shutdown guidance for a library.
3. For interaction or visual work, write down the task locus (the one region where the user's main decision happens),
   the user-visible states, key and focus behaviour, and the minimum supported size before changing layout.

## Framework-neutral rules

These hold for both frameworks. [Terminal interaction and visual design](references/terminal.md) gives the detail.

- One owner holds the terminal for the whole session. Nothing else writes to it, logs to it, or lets a background
  child process inherit it while the UI is active.
- Rendering is a pure function of current state: it starts no work, mutates no domain state, and draws the complete
  frame every time. Size comes from the current frame or the latest size message, never a stored previous layout.
- Each key is handled once, by the first owner in this order: blocking overlay, focused editor or control, active
  view, global actions. One binding table drives matching, enabled state and the help shown to the user.
- Focus and selection are different states and need different visual treatments.
- Measure text in terminal cells, not bytes or code points.
- Design in monochrome first; colour reinforces a role that a marker, modifier or position already carries.
- Keep file, network, subprocess and unbounded CPU work out of update and render paths.
- On shutdown, request cancellation without blocking, restore the terminal, then wait for background work. Waiting
  first can leave the user's terminal in raw mode behind a hung worker.

## Route by framework

| Need | Bubble Tea v2 (Go) | Ratatui (Rust) |
| --- | --- | --- |
| Model, messages, components, key routing, observable states | [architecture](references/bubbletea/architecture.md) | [architecture](references/ratatui/architecture.md) |
| Program or terminal setup, restoration, foreground child processes, signals, suspend | [lifecycle](references/bubbletea/lifecycle.md) | [lifecycle](references/ratatui/lifecycle.md) |
| Components or widgets, layout APIs, styles and colour, overlays | [elements](references/bubbletea/elements.md) | [elements](references/ratatui/elements.md) |
| Commands, ticks, streams, workers, cancellation | [background work](references/bubbletea/background-work.md) | [background work](references/ratatui/background-work.md) |
| Unit, view, buffer and PTY tests | [testing](references/bubbletea/testing.md) | [testing](references/ratatui/testing.md) |
| Frame cost, large lists and logs, message or redraw cadence | [performance](references/bubbletea/performance.md) | [performance](references/ratatui/performance.md) |

Read [terminal interaction and visual design](references/terminal.md) for layout, spacing, borders, colour, glyphs,
focus treatment, responsive tiers, feedback states, and the rendered verification matrix.

Read [operations and subprocesses](references/operation.md) only when accepted background work shows queued or running
state to the user, can be superseded or cancelled across an external write, or the UI owns non-interactive
subprocesses or custom signal handling.

## Finish

- Keys: the help the user sees lists the same bindings the router resolves, in every mode and focus context.
- Visual changes: inspect rendered output at the minimum size, one cell either side of each breakpoint, and the
  states in the [verification matrix](references/terminal.md#verification-matrix).
- Lifecycle changes: exercise setup, normal exit, error exit and panic restoration; only a PTY test proves the real
  terminal was restored.
- Background work: test cancellation, stale results, closed streams and shutdown with controlled channels, not sleeps.
- Run the repository's own format, lint and test commands, including `go test -race` for concurrent Go code. Report
  what ran and what could not be verified.
