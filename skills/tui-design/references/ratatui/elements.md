# Ratatui elements

Layout, widget choice, lists and tables, text input, overlays, charts and custom widgets. Checked against Ratatui
0.30.2 (`ratatui-widgets` 0.3.2). Visual rules (hierarchy, borders, colour roles, overlays) are in
[terminal design](../terminal.md).

## Contents

- [Layout](#layout)
- [Widget choice](#widget-choice)
- [Lists and tables](#lists-and-tables)
- [Text input](#text-input)
- [Overlays](#overlays)
- [Charts and progress](#charts-and-progress)
- [Custom widgets](#custom-widgets)

## Layout

Derive layout from the current area on every draw:

```rust
use ratatui::Frame;
use ratatui::layout::{Constraint, Layout};

fn render(frame: &mut Frame) {
    let [header, body, footer] = Layout::vertical([
        Constraint::Length(1),
        Constraint::Fill(1),
        Constraint::Length(1),
    ])
    .areas(frame.area());
    let [nav, detail] = body.layout(&Layout::horizontal([
        Constraint::Max(30),
        Constraint::Fill(1),
    ]));
    frame.render_widget("inbox", header);
    frame.render_widget("folders", nav);
    frame.render_widget("message", detail);
    frame.render_widget("q quit", footer);
}
```

Use `Length` for fixed content, `Fill` or `Min(0)` for regions that absorb space, `Max` to stop secondary
content from dominating, `Flex` for alignment and spacing, `Layout::areas` or `Rect::layout` when the count is
static, and saturating arithmetic for geometry constraints cannot express. Do not keep a `Frame::area` across draws.

## Widget choice

| Need | Widget | Note |
| --- | --- | --- |
| Prose or formatted detail | `Paragraph` | Wrap deliberately, expose scrolling |
| One-dimensional choice | `List` + `ListState` | Visible non-colour selection marker |
| Column comparison | `Table` + `TableState` | Identity and status before optional columns |
| Bounded completion | `Gauge`, `LineGauge` | Show value and unit |
| Recent trend | `Sparkline` | Current value and range nearby |
| Categories | `BarChart` | Label categories and values |
| Coordinates or time series | `Chart` | Bound points; label axes, units, scale |
| Scroll position | `Scrollbar` | Supplements position text |
| Blocking decision | `Clear` + bordered `Block` | See [overlays](#overlays) |

Compose standard widgets before drawing custom ones.

## Lists and tables

```rust
use ratatui::Frame;
use ratatui::layout::Rect;
use ratatui::style::{Modifier, Style};
use ratatui::widgets::{Block, HighlightSpacing, List, ListState};

struct Inbox {
    subjects: Vec<String>,
    state: ListState,
}

impl Inbox {
    fn render(&mut self, frame: &mut Frame, area: Rect) {
        let list = List::new(self.subjects.iter().map(String::as_str))
            .block(Block::bordered().title(format!("Inbox ({})", self.subjects.len())))
            .highlight_symbol("> ")
            .highlight_spacing(HighlightSpacing::Always)
            .highlight_style(Style::new().add_modifier(Modifier::BOLD));
        frame.render_stateful_widget(list, area, &mut self.state);
    }
}
```

`HighlightSpacing::Always` reserves the marker column so rows do not shift when selection appears. The symbol is the
non-colour cue; bold is reinforcement. `ListState` has `select_next`, `select_previous`, `select_first` and
`select_last`; the renderer clamps them, which is presentation repair, not a business transition. On filter, delete
or reload, reconcile selection by identity, define empty and no-selection behaviour, and clamp scroll.

`List::new` and `Table::new` collect their whole input every frame; for large collections pass only the visible
window (see [performance](performance.md#large-collections)). Keep headers visible, align numbers by unit, show sort
and filter state, and truncate description before identity. A one-column table is a list.

## Text input

Ratatui renders text but has no editor model. Own the text, the cursor in logical text, selection if supported, the
horizontal and vertical viewport, validation and submit and cancel outcomes, or use an editor crate the repository
already depends on. Move by grapheme and measure by display width, never by byte offset. Place the cursor with
`Frame::set_cursor_position`, keep it visible after edits and resize, and treat paste (`Event::Paste`, with
bracketed paste enabled) as its own input.

## Overlays

```rust
use ratatui::Frame;
use ratatui::layout::{Constraint, Offset};
use ratatui::widgets::{Block, Clear, Paragraph, Shadow};

fn render_confirm(frame: &mut Frame, name: &str) {
    let area = frame
        .area()
        .centered(Constraint::Length(44), Constraint::Length(5));
    let dialog = Paragraph::new(format!(
        "Delete {name}? This cannot be undone.\n\ny delete  n cancel"
    ))
    .block(
        Block::bordered()
            .title("Confirm")
            .shadow(Shadow::medium_shade().offset(Offset::new(1, 1))),
    );
    frame.render_widget(Clear, area);
    frame.render_widget(dialog, area);
}
```

Render in order: base view, non-blocking feedback, menus or completion, then the blocking overlay. `Clear` resets
the cells under an opaque overlay. `Block::shadow` (new in 0.30.2, presets `overlay`, `block`, `light_shade`,
`medium_shade`, `dark_shade`, `symbol`, `custom`) draws over the cells at the block's area plus an offset, so it
falls outside the cleared area; leave room for it. Trap focus inside a blocking overlay, show how to dismiss it, and do not stack blocking overlays.

## Charts and progress

Label units, scale, range and sample window. Bound stored and drawn points, derive density from the area, and handle
zero range, missing values and outliers. Pair series colour with a name, symbol or position. Use indeterminate progress
only when no bound exists.

## Custom widgets

Start with a render function. For a reusable widget library on 0.30, depend on `ratatui-core` only. Choose the trait
by state ownership: `Widget for &T` for immutable reusable widgets, `StatefulWidget` when the caller owns
presentation state, `Widget for &mut T` when mutation is intrinsic, `Widget` for an owned value when consuming is
simplest. Write to `Buffer` directly only for cell-level visuals composition cannot express, and keep domain
transitions out of rendering. The `unstable-widget-ref` traits carry compatibility risk.
