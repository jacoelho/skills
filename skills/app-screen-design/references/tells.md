# Tells

What to allow, what to avoid, which words to cut, and what a generated dashboard looks like. All of these are defaults
with reasons.

One test sits under every table here (*judgement*): each mark, border, colour, motion and string must orient the person,
show a state that can change, or lead to the next action. One that does none of these only shows that it could be made;
delete it rather than restyle it.

## Allowed on app screens, with limits

An app screen is read every day, and part of what page advice warns against is the structure of a working screen.

| Allowed | Limit |
| --- | --- |
| **1px borders** on cards, panels, tables, controls | About 1.1-1.3:1 against the ground on light; #1a1a1a on #000, #2e2e2e on #111. Buttons one step stronger (`control`); inputs, selects and checkboxes take `field`, at 3:1. A border or a shadow, never both |
| **Row rules** | 1px, 3-7% darker than the surface. No zebra, no header band |
| **Dashed lines** | Empty slots, reference lines, forecasts and pending outlines only |
| **Small labels** above values | 12-14px, sentence case, grey at 4.5:1. Meta and axis text 11-12px. At most one tracked uppercase label on a screen, such as a switcher's context label |
| **Rows of identical cards** | Peer metrics or objects only: 3-6 across, equal widths, one gap, no orphan, no icon on top. Prefer one divided card; mixed spans beat a uniform grid |
| **Monospace** | IDs, keys and code, or every figure as one style's decision. Otherwise tabular figures in the text face |
| **Pills** | Inside rows and beside a value only, 16-24px tall, a pale tint with dark text of the same hue. Never above a heading |
| **Index numbers** | Only as data: a rank, a node number |
| **Icons** | 14-20px outline, one set, grey: in the nav, before a label, or as a single affordance. A container only if neutral, or for node-type tiles in a builder |
| **Shadows** | On what floats. A resting card gets at most a small blur under 8% black |
| **A second typeface** | With one job: a mono for IDs or figures, a serif for one greeting |
| **A gradient** | Only as an area fade under one line chart; a flat tint is safer |

## Avoid

| Avoid | Instead |
| --- | --- |
| Gradients on grounds, buttons, cards, text and KPI tiles | Flat fills |
| Glows, glass, backdrop blur | Opaque surfaces one tone step from the ground |
| An icon in a coloured circle or tinted square on every KPI or card (0 of 23) | A label and a number |
| Rainbow charts: over four hues, a hue per bar, one subject in two hues | One hue per chart, neutrals for the rest |
| Sparklines on KPIs (0 of 23) | The trend in its own chart, or nowhere |
| Emoji in greetings, headings, labels, buttons, nav or empty states | Words; an icon from the screen's one set where it adds meaning |
| An eyebrow over a heading or card: a tracked uppercase or mono label, a section number ("01", "02"), slashes ("// Overview"), a fake system line ("System status: optimal") | The heading alone; numbers only as data, mono only for IDs, keys and code |
| An indigo or violet accent (#6366f1, #8b5cf6) or a diagonal gradient that no brand asked for; blurred colour blobs behind content | The style's or the brand's accent, flat; an opaque ground |
| A card nested only to group, or a tab or notch rising from a card's top edge | Space, a rule or a subheading inside one container; nest only at the levels the style sets |
| Placeholder names, vanity figures, totals that do not add up | Believable data computed from rows, listed in the report |
| Status colour on a zero or undefined change | Grey, or the change in words ("+4 (new)") |
| A dark or saturated sidebar on a light screen; a navy or slate dark theme | The page ground for the sidebar; true neutral darks |
| The accent on chrome: a tinted nav row with a left bar, coloured tab pills, a brand fill on every button | The accent on data and at most one control; a near-black primary. `accent-ladder` tints its active nav row by design |
| Uppercase tracked table headers, zebra rows, header bands | 12px grey sentence-case headers; rules or space |
| Left-aligned numbers, proportional figures in columns | Right-aligned tabular figures |
| A hero header, an illustrated welcome banner | A noun title at 24px |
| Pagination under a five-row overview list | Capped rows, "View all", the total |
| A title over 32px or a figure at 48px or more | An 18-32px title and figures at 16-40px; the greeting in `editorial-greeting` is the one exception |
| Icons in boxes down a list or on top of every peer card | One plain 16px icon where it helps, or none |
| Every row a different hue, a "left" amount in green on every budget row | Grey for what is fine; colour only on rows at risk or over |
| A screen that names no product and offers no action | The product's mark and scope in the shell; its main job one click away |
| Decorative imagery | The product's own data, or nothing |

## Copy

*Judgement.* A screen is worked in, not read: keep the words a person needs to act, and cut the rest. Most bad copy is
not badly written; it should not be on the screen. Decide whether a string exists before how it reads, and run this pass
before any phrasing or voice pass: polishing a string that should go only makes the wrong thing read better.

### The ladder

Walk each string down these rungs in order. Stop at the first that fires.

1. **Does the product's user need it for their task?** Development progress, open design decisions and notes for
   reviewers of this build go in the report (step 9), not on the screen, and so do prototype badges, sample-data
   warnings and demo controls. A brief asking to keep open questions explicit for review asks for them in the report,
   not for an in-app decision form; build a review interface only when reviewing is the product's own workflow.
   Operational approvals, blockers and evidence notes stay when they change what the product's users do.
2. **Is the value meaningless without the label?** Only then does a caption earn its place. "Retry limit" needs no "how
   many times we retry" under it; a bare "30" does need "seconds".
3. **Does it rule out a failure rather than describe a behaviour?** A line under Cancel saying it "keeps the files
   already transferred, unlike the old cancel" exists because of a fixed bug, and hands the person a worry they arrived
   without. The fix is the fix, not a caption about it. The same goes for copy defending a design decision or hedging
   about something that works ("this may look slow but it is not", "the count may be off for a moment").
4. **Rewrite without the failing part; if nothing is left, delete the element.** An empty `hint` prop comes off the
   component, and an explanatory `<p>` is deleted, not cut to a stub. Controls for reviewing this build go with their
   copy; renaming one does not give it a product task.

### What stays

Copy stays when the person cannot act without it:

- **A consequence at the moment of choosing**, under a destructive button: "Anything not yet synced is lost." Keep the
  consequence and cut any permission slip after it, such as "only use this when a sync is stuck": it tells the person
  when they may press a button they can already see.
- **A scope or compatibility fact the control cannot show:** "Works with keys issued after March; older keys need
  rotating first."
- **What an empty state means and what to do next:** "No projects yet. Create one and it will appear here."
- **Units, scale or format** on a bare value.

Copy needed only in a rare state appears in that state, not permanently on the screen.

### Common cuts

| Avoid | Instead |
| --- | --- |
| A grey line under every heading, a blurb under every list or menu item | A second line only when it states a fact the heading does not, or when names alone cannot tell items apart |
| Captions narrating what is visible ("This chart shows revenue", "Click below to get started", "Hover for details") | Nothing. Empty states, errors and destructive confirmations stay, as one or two sentences saying what happened and what to do next |
| Design notes in the interface ("(updates in real time)", "(powered by AI)") | Nothing, or a tooltip where someone would look for it |
| Facts chained with "·" or "\|" ("12 items · Updated 2m ago · Synced · v2.1") | The one fact the person acts on; a freshness stamp where staleness matters |
| A field's label repeated by its placeholder and helper text | The visible label; a placeholder only for a format, helper text only for a constraint |
| Slogans and staccato fragments ("Built different.", "Ship faster. Think less.") | A noun title |
| Hype verbs and formulas: elevate, supercharge, unleash, unlock, empower, streamline, seamless, intuitive, effortless, cutting-edge, next-gen, game-changing, revolutionary; "not just a dashboard, it's your command centre" | The task's plain verb and noun: "Assign bugs, track progress" |
| The build or the brief on screen: the stack ("Built with Hugo"), where processing runs ("Processed locally in your browser"), a phrase lifted from the brief ("One campus. One app.") | Nothing. A privacy or processing fact stays only when it changes what the person does, as a scope fact |
| The system's words for the person's thing: the server's state ("In the queue", "Not processed yet"), a field or enum turned into a label ("Save 3 contacts as known people" from `relation: known`) | What it means for the person, in their words ("Ready in about 5 minutes", "Mark 3 contacts as people you know") |
| A hint repeating its control ("Add a reference" over "Add a reference to something whose value you know") | A label that says it alone ("Add a known value"), and no hint |
| A disabled button relabelled as an instruction ("Select items to import") | The verb kept ("Import") with the reason beside it ([actions](components.md#actions)) |

**The deletion test.** Remove the string and look again. If the person loses nothing they need to decide or act, it
goes. A sentence that could sit unchanged on another product's screen ("Everything you need in one place", "Stay on top
of your work") fails by default: it names a feeling, not this product's data or jobs.

**Real state.** A status pill, badge, dot or stamp ("Live", "New", "Synced", "All systems operational") stays only if
it renders from a value the product tracks: a condition, a field, a query result. Markup that always renders with fixed
text is decoration; delete it. A value that cannot differ where it shows is decoration too: "Active" on the signed-in
person's profile, "Verified" beside the product's own logo. Mark the state that departs from the normal one
("Disconnected", "Sync failed", "Syncing, 3 left"), and leave the normal one unmarked. A mark animates only while a
process it reports is running, and stops when it ends. A pulsing loading skeleton is not a status mark.

### Working the pass

- **Read each string beside what surrounds it on screen:** the label, the value, the button. Redundancy is invisible in
  the string alone.
- **Cut whole clauses, not words.** Finding which half of a two-sentence hint does no work beats trimming "Leave this
  blank to use the default setting for your account" to "Leave blank for the default".
- **In a review, copy is one finding** listing each string as `file:line`, its current text, and the rewrite or `cut`,
  with the rung it failed in a few words. Leave strings that pass alone.

## Tells of generated dashboards

| Tell | What replaces it |
| --- | --- |
| A dark navy or tinted sidebar with a coloured active pill and a left bar | The sidebar on the page ground; a neutral grey pill, or the label brightening on dark |
| "Welcome back, Alex" with a waving hand and a subtitle | A noun title at 24/600 |
| Four KPI cards, each with an icon in a tinted circle | One container split by hairlines, label over value |
| A green "+12.5%" pill on every KPI | A delta on 9 of 20 screens, in words with its window; grey for zero |
| A sparkline on every KPI | The trend has its own chart |
| KPI values over 36px, bold, in the brand colour | The style's `fs-kpi` in ink, with the weight the style sets; `fs-answer` for the one leading figure |
| A gradient area chart with a smoothed spline and a dot on every point | A 2px straight line, usually no fill, no markers |
| A rainbow palette, a hue per bar or per chart | One hue per chart; the accent on data only |
| Gridlines every 20px, axis lines on both sides, a legend for one series | 3-5 faint lines, no y-axis line, no legend for one series, round ticks above the maximum |
| A fat donut with labels on the slices and a big total in the hole | A segmented bar with its parts' values in a legend table |
| Cards with a 16-24px radius, a 1px border and a large soft shadow | A border or a tone step, no shadow; one radius family |
| A zebra table under uppercase headers, with a checkbox, avatar, status chip and kebab on every row | Rules and alignment, 12px grey headers, one status mark, one action where needed |
| Left-aligned numbers in proportional digits | Right-aligned tabular figures, fixed decimals, units in grey |
| Saturated status chips with white text | Pale tints with dark text of the same hue |
| The accent on every button, tab and link | No filled primary on 12 of 23; near-black where there is one |
| A top bar with search, a bell and an avatar on every screen, or one mostly empty | No top bar on 9 of 23; otherwise it carries search, the switcher or the object's name |
| Export, Share and a date picker clustered by the title | Real actions only; a freshness stamp instead |
| Placeholder people, round vanity totals, growth on a week-old account | The product's own data at its real size, totals summed from rows |
| Pagination under a short list | Capped rows and "View all" |
| An equal four-up grid whatever the data, with orphan cells and stretched cards | A column count chosen by item count; spans that change by row and land on the same lines |
| Neon on dark, glowing borders, glass | True neutral darks, lightness steps, colour on the data |
| The kit's own face: Geist or Inter on #f8f8f8 with white 12px cards and no hue on the data, or lime on black | One face from the brief and one element only this product has |
| The "tasteful" kit that replaced the purple one: cream paper (#fbf9f5), an editorial serif (Fraunces, Playfair, Cormorant) with a mono, terracotta, clay or sage accents, "//" before headings | A ground and face from the product's world and the chosen style; a tint stays when it comes from the product's material, as the styles' ground options do |
| A pulsing dot or a "Live", "Synced" or "System ready" badge on a screen whose state never changes | Marks only for states that can change, animated only while a process runs (real state, under [copy](#copy)) |
| A coloured icon per category in a list | One grey icon set; colour, if any, on the numbers |
| Row actions, details or a delete icon that appear only on hover | Actions visible at rest; anything on hover also reachable by focus and touch ([actions](components.md#actions)) |
| An illustration and "No data yet" in an empty chart | The zero line drawn, and one sentence in the frame |

A screen with every tell removed and nothing in their place is a tidy template. What fills the space is the product: its own
data at its real size, the screen's one question answered by its biggest block, and a grid whose sums close.
