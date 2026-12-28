# UI tells: what the scanner flags, what it ignores, and why

Rates are "share of AI-built pages vs share of hand-made pages" from the audits
listed under [Sources](#sources). A layout code blocks when at least one audit
measured a gap of about four times (3.7 or more), the others point the same way,
and the maintainer's own rating (`by-eye.md`) calls it a fault too. Where the two
disagree, the rating decides and the row says so. Scanner exit codes:
0 nothing to settle, 1 `fail` findings, 3 only unsourced `verify` findings.

**Contents:** [Blocking tells](#blocking-tells-fail) · [Proof](#proof-verify) ·
[Advisory](#advisory-review) · [Not flagged](#deliberately-not-flagged) ·
[False positives](#known-false-positives) · [Sources](#sources)

## Blocking tells (`fail`)

| Code | Pattern | Detection in source | Measured |
| --- | --- | --- | --- |
| S01 | Eyebrow: small uppercase letter-spaced label, two or more per file | Tailwind `uppercase` with `tracking-wide`/`wider`/`widest`; CSS `text-transform: uppercase` with a positive `letter-spacing`. `<th>`, buttons and headline sizes are skipped. One instance is `review`; a CSS class counts as often as the scanned pages use it | 66.0% vs 6.8% (design-bench); 25% vs 5% for two or more (Plagio); 18% vs 5% (Design Lounge); 12 of 12 drafts vs 2 of 17 brand sites (Deutsche Stadtmarketing) |
| S03 | Icon tiles in different colours, two or more hues per file | fixed `h-N w-N` or `size-N`, or `p-2` to `p-4` around a lone icon; a `rounded-*`; a pale, low-opacity, strong or gradient fill; an icon, emoji or SVG inside. Tiles that share one tint are `review`, and so are greys; one strong tile alone is not reported. Initials and photos do not match | 11% vs 1% (Plagio); 38.7% vs 8.3% as an icon-card grid (design-bench); 20% vs 5% over three identical cards (Design Lounge). Rated: one quiet tint for all is fine, a new colour for each is the fault |
| S05 | One side of a box thicker than the others | 3px or more on one side and more than the rest: Tailwind `border-l-4` and the like, `border-*` in CSS or inline styles, an inset shadow, or a thin absolute strip (`w-1`, `::before`). Theme names such as `border-primary` or `var(--x)` count as a colour unless they name a grey. Plain grey on a square box is `review`. Skipped: quotations without a box, menus, tabs, timelines, diffs, spinners, resize handles, buttons, table lines, page headers and footers, two equal opposite sides | 14.0% vs 3.8% (design-bench); 4 of 12 vs 0 of 17 (Deutsche Stadtmarketing). Those audits counted coloured edges only; grey, strips and shadows are the maintainer's rating |
| S10 | Placeholder content: "Welcome back, John", John Doe, Acme Inc, lorem ipsum, example.com addresses | literal strings in markup; the `placeholder` hint of a field is skipped | Demo data left in shipped markup; not a rate, a defect |

## Proof (`verify`)

The scanner cannot tell a real quote from an invented one. `verify` means the
source is unknown. Keep what the owner supplied, take out what the owner says
is not real or what was written without a source in the current task, and
report the rest as unverified. Never delete on a guess.

| Code | Pattern | Why it is here |
| --- | --- | --- |
| S06 | Three or more standalone figures (`10,000+`, `99%`, `3x`, `4.9/5`), in markup or as `value: "10,000+"` in a component's data; table cells are skipped | A stat-number row appeared on 7% of AI-built pages and 0% of hand-made ones (Plagio) |
| S07 | Attributed quote: `<blockquote>`, a `testimonial` class, or "Name, CEO at Company" | In one same-brief test, three of five generated drafts carried an invented family testimonial (Kopf und Stift) |
| S08 | Star rows and `4.8/5` ratings | Five-star rows: 9% vs 2% (Design Lounge) |
| S09 | Counts and track records: "500+ customers", "Trusted by", "20 years of experience", "99.9% uptime" | Same failure as S07: a claim visitors will believe |
| S13 | Standalone money amounts, when the file has three or more standalone figures | Prices are facts; an invented one misleads a customer |

## Advisory (`review`)

| Code | Pattern | Measured |
| --- | --- | --- |
| S02 | Pill badge above the headline: `rounded-full` + small text + horizontal padding within 800 characters before the first `<h1>` | 27.7% vs 2.3% (design-bench); 17% vs 4% (Plagio). One small audit counted pill labels anywhere on the page and found them on brand sites instead (0 of 12 vs 6 of 17, Deutsche Stadtmarketing): the position above the headline is the tell. Rated: fine when it tells news with a date, a number or a place |
| S14 | Stock icon set (Lucide imports or classes) | 68% vs 4% (Plagio), 66% vs 8% for a default icon set (Design Lounge). The strongest marker measured, and reported only as a note: it identifies a toolchain, and replacing it is a brand decision |

## Deliberately not flagged

These are named in most "AI slop" lists. The first three are commoner on AI-built
pages, coloured glow clearly so, but rated as no fault: they are decoration a
project may want. The others did not separate the two groups by more than about
three times, several not at all, and for some the audits disagree.

| Pattern | Measured |
| --- | --- |
| Coloured glow | 23.0% vs 3.0% (design-bench) |
| Gradient text | 19% vs 10% (Plagio) |
| Italic or serif word inside the headline | 40.3% vs 7.6% (design-bench) but 5 of 12 vs 4 of 17 (Deutsche Stadtmarketing): mixed |
| Purple or indigo | Large purple surfaces 2% vs 6% (Plagio); purple accent 9.3% vs 3.8%, not significant (design-bench) |
| Gradients in general | 44% vs 26% (Plagio); 60.7% vs 25.0% (design-bench) |
| Glass / blur | 24% vs 15% (Plagio); 5.0% vs 4.5% (design-bench) |
| Emoji | 20% vs 14% in headings or labels (Plagio); 0% vs 2% as icons (Design Lounge) |
| Stock phrases ("supercharge", "seamless") | 9% vs 9% (Plagio); 9% vs 25%, commoner on hand-made sites (Design Lounge) |
| Inter or a system font | 51% vs 30% (Plagio) |
| Three or six cards as such | 30% vs 11% (Plagio) but 6 of 12 vs 6 of 17 (Deutsche Stadtmarketing): the tile treatment is the tell, not the count |
| Numbered steps 01/02/03 | 20% vs 7% (Plagio) but 4.7% vs 9.8% (design-bench): contradictory |
| shadcn/ui theme variables | 79% vs 6% (Plagio), which the audit reports without scoring: they identify a toolchain, not a look. design-bench found untouched shadcn defaults more often on its comparison sites (0.3% vs 4.5%) |
| FAQ sections | 21% vs 18% (Plagio) |

A tell is not proof of authorship: 47% of 425 Show HN pages from January to
August 2026 showed at least one, while about 2% carried markup from an AI site
builder (The Same Page).

## Known false positives

- **Brand rules.** The pattern may be the house style. The DESIGN.md format's
  own typography example prescribes uppercase labels with wide letter spacing.
  A written rule wins; record it with a `deslop-ok:` waiver.
- **Code samples and colour tables.** A published audit of 687 files found a
  raw-string scanner flagging markup inside `<pre>`/`<code>` and the word
  `indigo` in a terminal colour map. This scanner blanks comments, `<pre>`,
  `<code>` and `<svg>` before matching.
- **Scores.** The same audit scored a 99%-clean repository 68 of 100 because
  penalties were summed. This scanner reports findings per file and no score.
- **Second-generation defaults.** Removing one stock look invites the next:
  cream background, a display serif and a terracotta accent appeared in four of
  five drafts of one brief (Kopf und Stift), and Anthropic's `frontend-design`
  skill lists that cluster among the defaults to avoid. No rule can catch a
  look that has not been catalogued yet; derive choices from the subject.
- **Rendering.** Source cannot show contrast, overflow or spacing. Look at the
  page.

## Sources

- Plagio, "AI design tells, measured" (247 sites, 122 AI-built and 125 hand-made, sampled November 2026): https://plagio.dev/blog/ai-design-tells-measured
- Design Lounge review (44 AI-built and 60 hand-made sites, November 2026): https://www.designlounge.live/review
- design-bench, phase 0 report (300 model-generated pages vs 132 high-traffic sites): https://github.com/ombhojane/design-bench/blob/main/docs/REPORT-phase0.md
- Deutsche Stadtmarketing, "AI slop Webdesign" (12 generated drafts vs 17 brand sites, November 2026): https://www.deutsche-stadtmarketing.de/ai-slop-webdesign/
- Kopf und Stift, "KI-Slop" (one brief, five generated drafts, November 2026): https://kopfundstift.de/ki-slop/
- The Same Page (archived Show HN pages, 2016 to 2026): https://sloppatterns.com/research/the-same-page
- Audit of 687 React and Tailwind files and its false-positive traps: https://dev.to/princejain756/auditing-687-react-tailwind-files-for-vibecoded-ui-tells-and-catching-two-false-positive-traps-4jj7
- Anthropic `frontend-design` skill (default clusters; the brief outranks generic advice): https://github.com/anthropics/skills/blob/main/skills/frontend-design/SKILL.md
- Grant Evans, corrections counted in their own coding sessions (22 December 2026): https://x.com/gwevans6/status/2135441238375489556, and the skill made from them (MIT): https://github.com/gwevans/skills
- Gokhan Egri, ten points in one minute (24 December 2026): https://x.com/gkurttech/status/2136014514784989589
- Addy Osmani's summary of both: https://www.linkedin.com/feed/update/urn:li:activity:7542335907731922944/
- `unslop-anything` (MIT), rules and a study of app reviews: https://github.com/erkamyaman/unslop-anything
- DESIGN.md format specification (typography example): https://github.com/google-labs-code/design.md/blob/main/docs/spec.md
