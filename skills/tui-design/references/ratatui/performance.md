# Ratatui performance

Where frame cost comes from and how to keep work proportional to the viewport. Checked against Ratatui 0.30.2. For
measurement method in Rust, use release-mode benchmarks on fixed fixtures (for example with `criterion`).

## Cost model

Each `Terminal::draw` renders a complete frame into a fresh buffer, diffs it against the previous one, and writes
only changed cells. The costs are deciding to draw, building the visible widgets, layout, wrapping and styling, then
diffing and backend writes. Application-level dirty rectangles rarely help: they do not skip widget construction or
layout and make correctness harder. Never read files, call services, take locks or parse unboundedly inside a draw
closure.

## Draw only when something changed

Draw after accepted input that changed visible state, a visible result or coalesced progress, resize, an elapsed
visible deadline (animation, chord timeout), or invalidation after restoration or direct backend access:

```text
input or result -> bounded state update -> mark dirty -> one complete draw
```

Apply a bounded batch of updates and draw once. Compute the next deadline from a monotonic clock instead of a fixed
fast tick.

## Large collections

`List::new` and `Table::new` collect every item they are given each frame, even though rendering clips. Window
first:

```rust
use std::ops::Range;

use ratatui::Frame;
use ratatui::layout::Rect;
use ratatui::widgets::{List, ListState};

fn window(total: usize, selected: usize, height: usize) -> Range<usize> {
    if height == 0 || total == 0 {
        return 0..0;
    }
    let start = selected
        .saturating_sub(height / 2)
        .min(total.saturating_sub(height));
    start..(start + height).min(total)
}

fn render_log(frame: &mut Frame, area: Rect, lines: &[String], selected: usize) {
    let visible = window(lines.len(), selected, area.height as usize);
    let mut state = ListState::default().with_selected(Some(selected - visible.start));
    let list = List::new(lines[visible.clone()].iter().map(String::as_str)).highlight_symbol("> ");
    frame.render_stateful_widget(list, area, &mut state);
}
```

Keep selection and scroll as absolute model coordinates, translate to window-local `ListState` or `TableState`
for rendering, and show total count and truncation. For multi-line rows, window by measured terminal rows and key any
height cache by width and content generation. Bound retained logs by count or bytes and show that older lines were
dropped.

## Caching and traffic

- Cache only measured repeated work (highlighting, wrapping, search projection, chart downsampling). Key by every
  input (data generation, width, theme, wrap and tab settings, query), bound entries, and never hold a cache lock
  while drawing. Borrow data and allocate only viewport-sized values instead of cloning collections per frame.
- Downsample chart points to the horizontal cell resolution; more points in the same columns add cost, not
  information.
- Measure queue depth, batch size and control latency. Persistent saturation, slow cancellation or completions stuck
  behind progress are architecture defects, not render optimisations.

## Measure

Pair timing with structural assertions that survive noise, such as `materialised_rows <= viewport_height +
overscan`. Record frame-time percentiles, rows built per frame, retained bytes and input-to-visible latency on small,
typical and worst fixtures. Treat a regression threshold as a repository decision tied to fixed hardware.
