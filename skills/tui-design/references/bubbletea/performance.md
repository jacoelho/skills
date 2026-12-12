# Bubble Tea v2 performance

Where frame cost comes from and how to keep `View` proportional to the screen. Use
`jacoelho:programming-go-performance` for benchmark and profiling method. Checked against
`charm.land/bubbletea/v2` v2.3.0.

## Cost model

One message can cause routing and the state transition, child updates and commands, a complete `View`, Lip Gloss
styling, measurement and joins, then renderer diffing and terminal writes. `View` runs after every `Update`. Since
v2.1.2 the renderer stops its frame ticker when nothing changes, and since v2.3.0 it redraws only changed rows and draws
a changed view immediately instead of on the next tick. Those reduce terminal writes; they do not reduce the cost of
building the view string, which is usually where time goes.

`WithFPS` caps renderer frames. It does not bound `Update` calls, command goroutines, `Program.Send` callers or
`View` construction.

## Keep View proportional to the viewport

Build only what is visible:

```go
func visibleWindow(total, cursor, height int) (start, end int) {
	if height <= 0 || total == 0 {
		return 0, 0
	}
	start = max(min(cursor-height/2, total-height), 0)
	end = min(start+height, total)
	return start, end
}

func (m model) listView() string {
	start, end := visibleWindow(len(m.items), m.cursor, m.listHeight)
	var b strings.Builder
	for i := start; i < end; i++ {
		style := m.styles.text
		if i == m.cursor {
			style = m.styles.selected
		}
		b.WriteString(style.Render(m.items[i]))
		b.WriteByte('\n')
	}
	return b.String()
}
```

Keep absolute selection and scroll in the model, translate to window coordinates for rendering, and show total count
and truncation. For variable-height rows, window by measured terminal rows and key any row-height cache by every input
that changes wrapping (content generation, width, theme, wrap mode). Do not render a full log into a `viewport` and
let it clip.

## Messages and caching

- Coalesce progress, refresh and metrics before they reach `Update`; keep quit, cancel and completion independent of
  replaceable progress.
- Process a large accepted result in bounded chunks per message only when the continuation itself is bounded.
- An unbuffered message channel does not bound goroutines: producers pile up blocked in commands or `Send`. Measure
  outstanding commands and producers.
- Cache only measured work (syntax highlighting, wrapping, search projection, chart downsampling). Bound entries and
  bytes, include every input in the key, and keep caches owned by `Update` or immutable so `View` takes no locks.

## Measure

Prefer structural assertions that survive timing noise, such as rows materialised per `View` being at most the
viewport height. Time `Update` and `View` with Go benchmarks on fixed fixtures; do not invent
universal frame-time targets.
