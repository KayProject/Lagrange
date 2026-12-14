# Lagrange web: design foundations

Every component is checked against this file. Tokens live in `src/index.css`.

## Stance

Desktop first: compliance analysts read statutes at a desk, with a pointer and keyboard. The layout
still works down to 360px wide. Structure and behaviour follow the Apple HIG; the surface is our own,
a statute book: warm paper content, ink text, statutory wording in a serif, one ink-green accent.

## Type

Four sizes. Hierarchy comes from weight and colour before size.

| Role | Size | rem | Line height | Weight | Font |
|---|---|---|---|---|---|
| Title | 28 | 1.75 | 1.1 | 600 | system sans |
| Section | 19 | 1.1875 | 1.2 | 600 | system sans |
| Body, label, control | 16 | 1 | 1.25 (controls), 1.5 (prose) | 400 / 600 | system sans |
| Footnote | 13 | 0.8125 | 1.3 | 400 | system sans |
| Statute text | 17 | 1.0625 | 1.6 | 400 | Source Serif 4, self-hosted |

UI font: `-apple-system, BlinkMacSystemFont, "SF Pro Text", system-ui, sans-serif` (no download).
Statute text uses Source Serif 4 Variable from Fontsource, served from our own origin. 12px is the floor.

## Spacing

One scale, 4px base: `4 8 12 16 24 32 48 64 96`. Nothing in between, no arbitrary values.
4-12 inside a control or row, 12-16 between items in a group, 16 card padding on phones and 24 above,
24-32 between groups, 48-64 between page regions. 16px phone edge margin plus the safe area.

## Colour (semantic, both themes)

| Token | Light | Dark | Role |
|---|---|---|---|
| `--bg` | #f4f1ea | #151614 | page |
| `--paper` | #fbfaf6 | #1d1f1c | content surface (statute text, cards) |
| `--label` | #1c1d1b | #ecebe6 | primary text |
| `--label-2` | #4f524c | #b4b5ae | secondary text, 7:1 on paper |
| `--label-3` | #6b6e67 | #8d8f88 | tertiary, footnotes, 4.6:1 on paper |
| `--line` | #dcd8cd | #33352f | separators |
| `--accent` | #1f5f4a | #7cc4a6 | ink green: links, focus, selected |
| `--ins` / `--ins-bg` | #1f5f4a / #dcefe5 | #8fd6b5 / #1f3a2f | inserted wording, always underlined |
| `--del` / `--del-bg` | #8a2f24 / #f6e1dc | #f0a597 / #45231e | removed wording, always struck through |
| `--warn-bg` | #f7ecd3 | #3a3020 | refusal notice |

Meaning never rides on colour alone: insertions are underlined, deletions struck through, refusals
carry a heading.

## Targets

44px minimum hit region for everything clickable, both dimensions, 8px between neighbours.

## Radius and elevation

Radius 8 for controls and inner blocks, 12 for panels, 999 for pills. Two elevation levels: flat
(content, separated by `--line`) and floating (menus and the consent notice, one soft shadow).

## Motion

150ms for state changes, 250ms ease-out for things arriving. Motion only says where something came
from. `prefers-reduced-motion: reduce` turns transitions off.

## Legal

Terms, privacy and cookie notice ship with the build and are linked from the footer, with
`© {year} NAMITE STUDIOS` computed at render time. The app sets no cookies and runs no analytics;
it keeps the team name and the notice dismissal in localStorage.
