# dpresearch UI backlog

Logged by the AI Site & Detection desk and the lead's WEEKLY/MONTHLY site-improvement pass. WEEKLY ships at least 1 item,
MONTHLY at least 3 (one a new "special" chart). Before/after screenshots go in `docs/ui/<date>/`; anything that regresses is reverted.

## Benchmarks to study (log technique + link when studied)
| Site | Technique | Where we'd use it | Studied |
|---|---|---|---|
| Our World in Data | chart/table toggle, "download data" under every chart, source line under the figure | Charts, Models | – |
| Epoch AI | log-compute scatter with labeled frontier, notable-models database | Charts (frontier staircase), BPB | – |
| FT / Reuters graphics | annotated callouts on the line itself, mobile-first scrolly | AI over time | – |
| The Pudding | explorable explainer, slider-driven narrative | AI over time, Detector | – |
| The Economist | small multiples, restrained palette, chart titles that state the finding | Charts | – |

## Backlog (top = next)
1. AI rank bump chart: hover highlight + labels that avoid collisions (v1 shipped as static SVG).
2. Frontier staircase: best composite score over time, step chart with model labels at each step.
3. Price vs capability Pareto: draw the Pareto frontier line; log axis ticks; tooltips on tap.
4. BPB forest plot: point + 95% CI per model, VERIFIED/STALE/ESTIMATED colour.
5. Over-time slider polish: keyboard arrows step between milestones, milestone labels on the rail, swipe on mobile.
6. Statement-shift timeline: one lane per leader, positions as labeled markers over time.
7. Detector reliability diagram (from `detector_eval.json` bins) and accuracy trend line.
8. C2PA signature verification in the browser (`@contentauth/c2pa-web`, WASM) instead of presence-only detection.
9. Table: sticky first column on mobile; CSV download for each table.
10. Lighthouse: self-host fonts if added; check contrast of movement colours on white.

## Shipped
| Date | Item | Screens |
|---|---|---|
| 2026-12-09 | Initial site: 13 tabs, over-time slider + compare, detection tracker, detector | – |
| 2026-12-13 | Models/Overview ranked by Arena rating with 95% CI (AA separate), effort variants folded, column info buttons, BPB hidden until data (rework branch, see docs/rework-evidence.md) | docs/ui/2026-12-13/ |
