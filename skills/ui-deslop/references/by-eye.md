# By eye: the rest of the list, and where it comes from

The maintainer judged 122 pairs of the same screen, without and with one rule, and
rated how much each rule helps (December 2026). These ratings are one person's
eye, **not a measurement**; the measured rates are in `tells.md`. The rules
rated highest are points 1 to 10 in SKILL.md; points 11 to 14 come from other
designers and were not rated. A rule of the project always wins over any of them.

**Contents:** [Relevant](#relevant-fix-in-the-parts-you-touch-report-the-rest) ·
[Minor](#minor-mention-fix-only-when-it-adds-to-the-clutter) ·
[From other designers](#from-other-designers-not-rated) ·
[Judged and left out](#judged-and-left-out)

## Relevant: fix in the parts you touch, report the rest

**Space and surfaces**
- Rows of one list share one surface with thin lines between them; a card is for something you can move, open or pick.
- A surface is set apart in one way: a border, or a shadow, or a tint. Panels that belong to the page get no shadow; menus and dialogs do.
- One separator per boundary, and space first. No divider that fades out.
- A heading sits closer to its own text than to the text before it: at least twice as much space above as below.
- The number of items chooses the columns: four become two by two or a list, never three and one.
- Boxes of different size mean different importance; no mosaic for a plain list of features.
- Inner corners are smaller than outer ones: outer radius minus the padding between them, while that is more than zero.

**Content**
- At most three or four numbers in a row at the top, one of them the main one.
- A card in a list shows a name, the one or two facts needed to choose, and one action.
- The headline says in a few plain words what the thing does and for whom.
- A state is shown once: a word, with a small dot or a colour if it needs attention.

**Tables, tags and people**
- Circles, icons and tags may stay in a table when they share one quiet colour; only a problem gets a strong one, and each cell says one thing.
- Notes in a list share one quiet tag style; only the one that needs attention gets a colour.
- Circles with initials share one quiet tint, or show a real photo.

**Type and forms**
- Text people need to read is 13 px or larger with a contrast of at least 4.5 to 1; body text is 15 or 16 px with a line height near 1.5.
- The title is at least one and a half times the size of the text.
- More than two lines of text, lists and forms are left-aligned.
- Headings, labels and buttons use sentence case; names keep their capitals.
- A field is as wide as what goes into it, a button as wide as its words; a form stops at about 480 to 560 px.
- A sign-in page needs a name, the fields, one main button and every way to sign in it already has. Gradient, floating card and logo tile only where the design system has them.
- The small label with a dot above a headline stays when it tells news with a date, a number or a place. Empty praise goes.

## Minor: mention, fix only when it adds to the clutter

- Cards inside cards. Fine in a design that is built from cards.
- A purple-blue gradient that is not in the project's own colours; glass panels, if the design system has none.
- Nine actions in one toolbar; keep the needed ones, put rare ones in a menu, set delete apart.
- A subtitle that repeats its heading; text that describes the interface; a closing block that says nothing new.
- A quotation that is only praise. One concrete sentence with a named source is good, stars included.
- "Submit" where the button could say what happens.
- Emoji where the project has an icon set. Icons and emoji are both welcome.
- Common, not bad, never changed unasked: a headline in two colours, 01/02/03 on features, "Welcome back" as a title, capsule tabs, an arrow button on a linked card.
- A pulsing dot on something that does not change; "View all" with nothing more to see; things that jump on hover; whole sentences in bold.

## From other designers: not rated

Points 11 to 14 and this section condense three public lists of December 2026: Grant Evans, who
had the corrections in more than 4,000 of their own coding sessions counted; Gokhan Egri's ten-point
video; and the rules of `unslop-anything`, which start from what app reviews complain about (links in
`tells.md`). Fix these in the parts you touch, report the rest.

- Data nobody acts on goes: record counts, "booked 3 days ago" on every row, a share bar beside a number.
- A long list starts with its summary and stops at a sensible length with "Show more".
- A section that does not apply is hidden. An empty one says what will appear here and how to add the first.
- The thing the screen is for is visible without scrolling on a 14-inch laptop. Text uses the free width before it is cut.
- An error says what happened and what to do next, never just that something went wrong.
- The open tab and the filters live in the address, so a view can be shared and survives a reload.
- Selection never changes the font weight: the text around it moves.
- Everything is readable at rest; no text waits for a script or a scroll to appear.
- No promotion, rating request or AI helper stands between a person and what they came for.
- Spacing and corners come from a few steps, not from 7, 11 and 13 px picked by eye.
- Integrations show their logo, if the project has the file.
- A "New" badge with no end date, "No credit card needed" under every button, a slogan of one-word sentences, numbers that count up from zero: mention them.
- The same fix goes to the sister pages, with the component the project already has.

Some of these lists also ban glow, every gradient, sparkle and decorative icons, tiles with numbers and
monospace. The maintainer rated those as no fault, so they stay in the next section.

## Judged and left out

Named in many "AI slop" lists and rated as no fault, or liked. Do not report them:
icon cards in a row, an icon that repeats its word, gradient text, gradient borders,
coloured glow, an italic headline word, check marks in green circles, rows of big
numbers, number cards with a chart and a table as a start screen, small curves, faded
chart fills, colourful ring charts, bars for skills, growth arrows, a banner inside an
app, a busy side menu, badges in the top bar, tinted card bands, a highlighted plan, a
card around a single thing, decorated empty screens, option cards, dialog icons, two
buttons at the top, arrows after links, grid and light-spot backgrounds, drawn window
frames, dark footers, monospace as decoration, large faded icons, gradients in place of
photos, floating cards on pictures, sparkle icons, logo rows, stacks of faces, many
text sizes in one card, a value at the far side of its label, several ways to open one
row, a line beside a quotation, a chart legend apart from its lines.

Whether a number, a quote or a logo is **true** is another question. The scanner still
asks for the source (`verify`).
