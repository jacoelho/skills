# Ratatui application architecture

State ownership, the event loop shape, components and key routing for Ratatui applications. Checked against
Ratatui 0.30.2 with Crossterm 0.29. Ownership and module structure here are skill policy, not Ratatui contracts. For
executors, admission and worker shutdown read [background work](background-work.md).

## Contents

- [Choose the smallest pattern](#choose-the-smallest-pattern)
- [Direct loop](#direct-loop)
- [Message loop](#message-loop)
- [Components](#components)
- [State](#state)
- [Keys, actions and chords](#keys-actions-and-chords)
- [Code layout](#code-layout)

## Choose the smallest pattern

| Situation | Use |
| --- | --- |
| One input source, no background work, few transitions | Direct key-to-action handling on `App` |
| Timers, process notifications or worker outcomes share transitions | Typed `Message` values through one update path |
| Regions own disjoint state and behaviour | Concrete components with local update and render methods |
| State shared across regions | One owning `App`; pass borrowed views to renderers |

Do not add `Message`, `Effect`, a task runner or component traits only to match a template. Keep a sound existing
pattern unless the change exposes a concrete ownership, lifecycle, testability or performance defect.

## Direct loop

Map backend events to semantic actions at the boundary, mutate state in `App`, and draw from borrowed state:

```rust
use ratatui::crossterm::event::{self, Event, KeyCode, KeyEvent, KeyEventKind};
use ratatui::widgets::{List, ListState};
use ratatui::{DefaultTerminal, Frame};

enum Action {
    Up,
    Down,
    Quit,
}

struct App {
    items: Vec<String>,
    list: ListState,
    quit: bool,
}

impl App {
    fn update(&mut self, action: Action) {
        match action {
            Action::Up => self.list.select_previous(),
            Action::Down => self.list.select_next(),
            Action::Quit => self.quit = true,
        }
    }

    fn render(&mut self, frame: &mut Frame) {
        let list = List::new(self.items.iter().map(String::as_str)).highlight_symbol("> ");
        frame.render_stateful_widget(list, frame.area(), &mut self.list);
    }
}

fn action_for(key: KeyEvent) -> Option<Action> {
    if key.kind != KeyEventKind::Press {
        return None;
    }
    match key.code {
        KeyCode::Up | KeyCode::Char('k') => Some(Action::Up),
        KeyCode::Down | KeyCode::Char('j') => Some(Action::Down),
        KeyCode::Char('q') => Some(Action::Quit),
        _ => None,
    }
}

fn run(terminal: &mut DefaultTerminal, mut app: App) -> std::io::Result<()> {
    while !app.quit {
        terminal.draw(|frame| app.render(frame))?;
        if let Event::Key(key) = event::read()? {
            if let Some(action) = action_for(key) {
                app.update(action);
            }
        }
    }
    Ok(())
}

fn main() -> std::io::Result<()> {
    let app = App {
        items: vec!["alpha".into(), "beta".into()],
        list: ListState::default().with_selected(Some(0)),
        quit: false,
    };
    ratatui::run(|terminal| run(terminal, app))
}
```

`ratatui::run` initialises the terminal, installs a panic hook that restores it, runs the closure and restores on
return. Blocking `event::read` fits only while terminal input is the only event source; see
[lifecycle](lifecycle.md#event-loop-wakeups) for the alternatives.

## Message loop

When several input families must be ordered together, route them through one path:

```text
key -> Action ----------+
timer / notification ---+--> Message --> App::update(&mut self) --> state, Effect
worker outcome ---------+                                             |
                                                       effect runner -+--> Message
```

`Action` is user intent, `Message` is any ordered input to transitions, `Effect` is external work a transition
requests and something else executes. Add `Effect` only when transitions request work. Register accepted work before
handing it to a runner, attach identity and a generation when operations can overlap or be superseded, and keep
malformed, unavailable, cancelled, stale and failed outcomes distinct from empty success.

## Components

Create a component only for a region with independently owned state, meaningful local event handling, independent
rendering, and a boundary that narrows the parent API. A component may update its own state and return an action or
message; it does not mutate unrelated state or start work from rendering, and it never runs its own event loop.

## State

Model what users observe and do: mode, focus, selection and scroll, loaded data, operation status and errors,
overlays, search and filter. Use enums for exclusive states rather than interacting booleans:

```rust
enum Mode {
    Browse,
    Search { query: String },
    Confirm { target: ItemId },
}
```

Keep domain identity separate from presentation indices. Ratatui's stateful widgets repair `ListState` and
`TableState` during rendering (clearing selection on an empty list, clamping an out-of-range index), so a
render-mutated index cannot be the business identity; reconcile by identity on filter, delete and reload. Rebuild hit
regions from the layout of the current draw instead of storing geometry.

## Keys, actions and chords

Route `(mode, focus, key sequence) -> Action` in priority order: blocking overlay, focused editor, active view,
global. Use one binding table for routing, configuration and displayed help; leaf widgets never inspect global
bindings.

On Unix, Crossterm reports `KeyEventKind::Repeat` and `Release` only after keyboard enhancement flags are pushed;
on Windows it reports release events by default. Act on press, accept repeat explicitly for navigation and editing, and ignore
release.

For chords, own explicit router state: routing context, pending prefix, monotonic deadline and binding generation.
Define whether a binding that is also a prefix fires or waits, whether a mismatching key is dropped or replayed from
the root, the timeout and its clock, reset on mode, focus, overlay or binding changes, and how the pending prefix is
shown. A blocking read with no deadline cannot expire a prefix; use a timer-aware loop.

## Code layout

Start with `main.rs` (composition and lifecycle), `app.rs` (state and actions) and `ui.rs` (layout and
rendering). Split further by responsibility only when a real boundary appears (`message.rs`, `input.rs`,
`terminal.rs`, `ui/theme.rs`, `ui/widgets/`). Keep domain state out of `ui` and backend-specific input and
terminal code at the edge.
