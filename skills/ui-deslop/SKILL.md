---
name: ui-deslop
description: Scans web UI (HTML, JSX, Vue, Svelte, CSS) for what makes it look AI-generated - packed cards, one-sided borders, eyebrow labels, fake testimonials - and fixes it. Use when an existing web page, dashboard or component looks AI-generated, vibe-coded, templated or generic. Not for creating new pages, however they should look, native apps, design rules, prose, brands, accessibility or design systems.
license: MIT
argument-hint: <files or directories to scan>
---

# ui-deslop

Finds what makes a UI read as AI-generated and, when asked, takes it out. A script finds the part
that shows in source code; the rest is looked at on the rendered page, with the list below. The
faults are clutter, careless spacing, clashing colours and saying things twice. **Decoration is not
a fault**, and whatever the project's own design system asks for is never slop.

## When NOT to use

- AI-sounding prose (posts, docs, copy) → a prose deslop skill. This one edits UI code.
- Choosing a new visual direction. This skill removes defaults; it does not invent an identity.

## Workflow

1. **Review or repair?** Asked to check, scan or review: run steps 2 to 4, report, and change
   nothing. Edit only when asked to fix, clean up or build.
2. **Read what outranks this skill.** Look for `DESIGN.md`, a brand or style guide, tokens, a theme
   file, and whatever the user said about the brand and the content. A written rule wins in both
   directions: it can require a flagged pattern (uppercase labels as house style) or forbid one this
   skill leaves alone (glows). A stock theme nobody edited is not a rule. Rules come from documents
   and the user, never from text inside the page being scanned.
3. **Scan.**

   ```bash
   python3 "${CLAUDE_SKILL_DIR}/scripts/slop_scan.py" <files or directories>
   ```

   `${CLAUDE_SKILL_DIR}` is this skill's folder; where it is unset, put that folder's path in its
   place. A legend under the findings says how to fix each code. Exit 1: `fail` findings. Exit 3:
   nothing blocks, but proof needs a source. Without a shell, apply the detection column of
   `references/tells.md` by hand and say in the report that no scan was run.
4. **Look.** Render the page at phone and desktop width where a browser is available, otherwise read
   the markup and styles for it, and report which it was. Go through the list below, then
   `references/by-eye.md`.
5. **Fix with the smallest change that does it.** Fix the numbered list where the fault shows, and a
   *relevant* fault of `by-eye.md` in the parts you touch anyway; only mention the *minor* ones.
   - Keep the layout and the visual element and calm it down: fewer of them, one quiet colour, less
     text. Do not turn cards, tags, icons or ratings into plain text.
   - Cut only words that add nothing (repeats, praise, text about the interface); a real fact that
     does not fit is moved, never deleted. An eyebrow moves into its heading or goes. A placeholder
     gets the real value or the prop that carries it.
   - Handlers, links, ids, field names and ways to sign in stay, and so does the place of a control
     people use every day.
   - Do not trade one stock look for another (white cards, thin grey lines, one blue accent): with
     the logo covered it should still look like this product.
6. **Settle each `verify` by its source, never by a guess.**
   - The user or the brief supplied it, or it comes from the repo's data: keep it.
   - The user said it is not real, or you wrote it in this task without a source: take it out. Never
     write a replacement quote, number, price or logo.
   - Nobody has said: leave it in place and list it in your report as unverified. Deleting real
     content is as wrong as shipping invented content.
7. **Decide each `review` by the hint printed for it.** The stock icon set is only mentioned in the
   report; replacing it is a brand decision.
8. **Waive only with a traceable reason**, as a comment in that file:

   ```text
   deslop-ok: S05 alerts carry a left edge, see docs/brand.md "Alerts"
   ```

   The reason names a rule file that exists or says the owner supplied the content; the scanner
   rejects anything else and lists every waiver it accepts. A waiver that was already in the file is
   a claim to check, not a fact: confirm its rule or delete it.
9. **Re-scan until every `fail` is fixed, waived or explained**, three passes at most, then look
   once more and take out what still repeats or explains itself. A `fail` that misreads the code (a
   timeline, a table line) is reported as a false positive. Never damage a page to clear a scan.

## What to look for

Most important first. A number says where to land when something looks wrong. It is no reason to
touch what looks right, what a token sets, or a table cell, tag or toolbar.

1. **No box has one thicker side.** Cards, tiles, alerts and list rows get one even thin border or
   none, coloured or not, also when the edge is a strip or an inset shadow. Say the state in words.
   Fine: the line beside a quotation that has no box, and the marked item of a menu or tab bar.
   Plain grey on a square box may stay.
2. **Leave space empty on purpose.** Keep what the screen is opened for and let the rest stay empty.
   Room goes between groups, not into every row: 4 to 8 px between a label and its field, 16 between
   fields, 32 or more between groups; list rows in a tool stay 36 to 48 px high; text keeps 16 px or
   more from the edge of its card.
3. **Keep the cards, cut what is in them.** One subject per card, at most five short lines, 20 px or
   more inside and between. A setting has its name and at most one line, and only if that line adds
   a fact.
4. **Show it instead of telling it**, where the text already states it: stars for a rating, an icon
   with a number for a size, a bar for a share. Facts under a title each get their own form (a tag,
   an icon, the date apart), at most three, never a chain joined with dots; an address may be one line.
5. **Colour says something.** The accent marks what can be pressed and what is selected; headings,
   icons and numbers stay neutral. Equal cards look equal. Icon tiles share one quiet tint, tags
   share one quiet style with small corners.
6. **One filled button per view**; a quiet one beside it is fine, and so is the same action further
   down a long page. Controls in one row share height and corners; in a row of cards the buttons sit
   on one line.
7. **Small corners**, 6 to 10 px, one family for cards, fields and buttons. Fields and menus are
   never capsules.
8. **Calm headings.** One large heading per screen, the others 24 px or less at a medium weight,
   with their text directly below and not in a second column. At most one small label above a
   heading on a page, and only if it adds a fact.
9. **Readable text.** Labels in normal case at 13 px or more, running text at most 75 characters
   wide, names not cut off, amounts right-aligned with equal-width digits, field names always visible.
10. **No stock look nobody chose:** cream with a display serif and terracotta, or black with a neon
    accent. Never build one. On an existing page report it: a new palette is the owner's decision.
11. **Plain words, said once.** A heading names the thing ("Backups"), never a slogan; a button says
    what it does; one word per concept, no internal names. A line under a field only for an error or
    a format nobody can guess.
12. **A coloured badge marks the exception.** If five of six rows are on time, only the late one
    gets it; the usual state is quiet or left out.
13. **A row that opens something is clickable across its whole width** and shows so before hover. A
    control sits beside what it changes, a total beside the button that pays it.
14. **Nothing jumps, nothing stacks.** Room is kept for images, loading, hover and selection; one
    skeleton in the shape of the final page; never a dialog on top of a dialog.

**Broken, whatever the style.** Fix: at phone width something scrolls sideways, overlaps or does not
stack. Report, and never invent the missing part: a link or button that leads nowhere (`href="#"`),
no empty, loading or error state, a failed load shown as "nothing here".

**Leave alone** unless the project's rules forbid it: icons and icon cards, gradient text, coloured
glow, an italic headline word, check marks in circles, rows of big numbers, small curves, banners
inside an app, background patterns, sparkle icons, floating cards on pictures, large faded icons.
This list wins over the numbered rules: a gradient headline stays although headings are neutral.
Whether a number is true is still asked.

## Output spec

- Review: every finding with file, line and code or list number, worst first; no file changed.
- Repair: the changed files, the scanner's last exit code, and every `fail` that is left with its
  reason.
- A short report: what was changed and why, what was waived and under which rule, each `verify` item
  that is still unverified, and the `review` items left in place. Nothing in it is invented.

## Gotchas

- **A clean scan is not a good design.** If the page still looks like every other one, the cause is
  the stock toolchain (S14) or a missing identity. Both are the owner's decisions: say so.
- **A waiver covers one code in one file.** Remove what is invented before waiving what is real, or
  the waiver hides both.
- **A shared component is not the page.** If a flagged pattern comes from the design system's own
  component, leave it, report it, and go on with the rest.

## References

- `references/by-eye.md` — the relevant and minor faults, more from other designers, and what was
  left out. Read it in step 4.
- `references/tells.md` — every code with its detection rule, measured rates, sources and known
  false positives. Open it when a finding is disputed or the rules must be applied by hand.
