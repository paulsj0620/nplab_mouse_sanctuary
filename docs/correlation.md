# Correlation workspace — 2026-12-09

Graph → Correlation is next to Infection in the existing quick comparison controls.

## Use

1. Select Experiment → Diet → Mouse, or combine the Basic diet / DI / Infection group buttons. Fully selected groups toggle off; partially selected groups toggle to all eligible members. Counts and partial selection are shown. Group buttons affect the full group regardless of the search filter; Clear removes all selections. Saved Global Exclusions remain excluded. Correlation selection does not write those settings.
2. Choose X and Y panels, organ, statistic, timepoint and replicate. T Cell Panel / Treg Panel automatically select their measured subsets; Y may be Histology or another panel. Different metric definitions remain separate even when their names match; metric IDs distinguish them.
3. Generate the heatmap. Each cell shows Pearson r and its actual paired-mouse n. Click or press Enter/Space to select up to three cells, including nonsignificant cells. Select a cell again to remove it; use View selected plots to move to the comparison.
4. Each selected scatter plot shows one point per paired mouse, diet colors/shapes, an OLS line and a 95% confidence band for the mean response. Select a point to identify its mouse. Tables include original values and omission reasons. SVG, PNG and CSV exports are available.

## Statistical contract

- Pearson two-sided p using SciPy; no rank transformation, imputation, unit rescaling, technical replicate averaging or data merging.
- Features are identified by metric ID + explicit timepoint + replicate. Pair only the same mouse ID. NULL/nonfinite values and ambiguous multiple observations are omitted; zero remains measured.
- At least three paired mice and nonconstant values are required. Self-correlation is not tested. Missing/unavailable results are gray NA, not zero.
- Default stars use raw p: * <0.05, ** <0.01, *** <0.001. Optional BH-adjusted p uses every unique valid variable pair in the current heatmap; mirrored pairs are counted once. Exact numeric values are retained in CSV.
- Selected experiments/diets are pooled, without covariate adjustment. The selection, per-cell n, original units, adjustment basis and confidence-band definition are shown. Significance does not establish causality.
- Data revision includes roster, feature definitions and measurements. Requests from stale catalogs are rejected. Result CSV includes revision and result SHA256; mouse CSV includes source record IDs.
- Infection provides observed body weights at explicit dpi. Survival/censoring times are not converted into continuous correlation outcomes. Original H2/H3 survival calculations remain separate.
- Limits: 100 features per axis, 2,500 cells per request. Very wide heatmaps scroll horizontally and export their full canvas. PNG is bounded to 8,192 px on the longest side; SVG retains vectors. No journal-specific compliance is claimed.

## Mouse strain

`mice.strain` stores the user-confirmed numeric Perakakis ID rule: 1–183 = Foxp3 YFP-cre; >183 = C57BL/6. Existing numeric IDs receive an audited, one-time schema/data migration. Later edits persist with normal version checks and audit history. New imported numeric mice receive the rule automatically.

Data → Mouse list and its roster CSV include strain; mouse editing supports corrections. Infection roster/outcome tables also show strain. Unmapped HH IDs remain unknown: their digits are not Perakakis IDs. Infection JSON retains the supplied mapping and the added strain metadata.

The Correlation selection warns before combining known strains, or DI and Infection even when some strain values are unknown. Cancel preserves selection; proceed is an explicit acknowledgement of that selection. The server independently enforces acknowledgement. This does not imply the cohorts are biologically interchangeable.

## Implementation and validation

- `scripts/statistics/correlation.py`: catalog, pairing, inference and confidence intervals.
- `scripts/app/strains.py`: ID rule and audited idempotent migration.
- `static/correlation.js`, `static/correlation.css`: isolated Graph workspace, dialog, accessible tables, vector/canvas exports and EN/KO controls.
- Existing login/CSRF gates protect both API routes. Analysis is read-only.
- Python 3.12.16 / SciPy 1.16.3: 66 targeted Python regression tests, including 12 new correlation/migration/HTTP tests. 34 existing JavaScript chart/language/survival tests.
- Browser checks on a separate local DB/account: experiment hierarchy, automatic T Cell/Treg axes, Histology/other-panel selection, heatmap click/keyboard, mouse point inspection, raw/BH mode, mixed-strain cancel/continue, language selection retention, normal/Infection tab return and Data strain column. 600px layout has no document-wide horizontal overflow. Actual SVG/PNG downloads inspected; browser error log empty.
- Local database is not synchronized to production. Example PNGs supplied by the user are design references, not source values. Differences in n/r from those examples can follow from the actual local data, feature definition and saved exclusions.

## References and software guidance

- [SciPy pearsonr](https://docs.scipy.org/doc/scipy/reference/generated/scipy.stats.pearsonr.html).
- [SciPy false_discovery_control](https://docs.scipy.org/doc/scipy/reference/generated/scipy.stats.false_discovery_control.html).
- Figure integrity/accessibility review used Scientific Visualization skill guidance: Kassis, T., Agarwal, V., He, Y., Patel, D., & Brueckner, A. M. (2026). [Scientific Agent Skills: A Library of Procedural Knowledge for Research Agents](https://doi.org/10.48550/arXiv.2609.00065). Current arXiv record checked 2026-12-09 (v2).

## 2026-12-09 setup workflow

Correlation uses the same selected pill as the other Graph comparison tabs. Setup proceeds through Select dataset → Heatmap axes → Results. Desktop X/Y controls share a row; narrow screens stack them. Navigation actions remain outside the scrollable settings card. Generating moves directly to the full-width results; the step buttons reopen settings without losing selections. Changing inputs invalidates the previous result. The redundant Heatmap ready status is removed; calculation and error messages remain accessible.

Verified locally at 1280×720 and 600×850: dataset selection, axis defaults, generation, keyboard cell/scatter opening, step return, and English/Korean state retention. No statistical or data-model changes.

## 2026-12-09 result viewport sizing

On-screen plots now reserve space for card headings, descriptions and table summaries. Scatter plots never grow beyond their native 900px width and shrink with available viewport height. Heatmaps fit the available height down to 80% scale; larger matrices scroll inside the chart to preserve readable labels. Resizing, returning to Results, and changing the inspected point update the fit. SVG/PNG exports still use the full-size generated SVG, without the display-only dimensions.

Browser checks: 1920×929 and 1920×845 (portal content height), 1280×720, and 600×850. At 1920×845 the heatmap card ends at y=807 with all chart content visible, and the scatter card ends at y=816. At 600px there is no document horizontal overflow.

## Full heatmap fit (current behavior)

At the user’s request, heatmaps now fit both width and height without internal scrolling. All rows, columns and legend scale together; large matrices therefore have smaller text. This supersedes the 80% minimum and internal scrolling above. Full-size SVG/PNG exports are unchanged. Verified 52-column and 25-column heatmaps across desktop and 600px widths, including last-column keyboard selection.

## Mixed-strain warning by study

The warning lists selected, non-excluded mice by study type and their recorded strain, with a count for each combination. C57BL/6 displays as C57BL/6 (B6); missing strain remains a separate Unknown strain row. DI, Infection and Basic diet are not assigned a strain merely from their study type. English/Korean display, cancel preserving the prior selection, and accept applying the selection were checked locally.

## Readable responsive heatmap (current behavior)

The on-screen heatmap now uses semantic tables with 12px axis names, 15px r values and 11px paired counts instead of scaling SVG text. Columns wrap into balanced consecutive blocks according to available width; each block repeats the Y labels, and range captions identify its X subsets. Every cell retains its original result index, color, stars and paired count. There is no chart-internal scrolling. Very large matrices or narrow screens extend the page vertically rather than shrinking text. The SVG/PNG export renderer is unchanged.

Verified a 25-column Treg matrix as one block at 1920px and two blocks at 1280px; all 50 cells appear exactly once. Verified 52 T Cell columns / 104 cells at 600px, all matched to the existing results table, plus keyboard last-cell scatter activation.

## Up to three scatter plots

Cells toggle selection in order, with numbered badges and a 0–3 count. A fourth selection leaves the existing three intact and asks the user to remove one first. View selected plots scrolls to the comparison after selection; each card has its own point inspector, remove action and SVG/PNG/paired-mice CSV export. Wide screens show three columns, medium screens two, and narrow screens one. Display charts use compact geometry for comparison while exports retain the original 900px vector canvas. Changing inputs or regenerating clears the selection; language changes and responsive heatmap reflow retain it.

Verified three selections, fourth-cell rejection, toggle/remove/clear, keyboard selection, language persistence, independent point inspectors, 600px stacking without page overflow, and an actual SVG export with viewBox 0 0 900 610.


## Dataset selection visibility

The dataset card and Experiment → Diet → Mouse tree use page scrolling, without an internal height limit. Selected mice only, Expand all and Collapse all help review the selection; mouse rows form a responsive grid. Counts distinguish displayed mice, displayed selections and selections outside the current filter. An explicit End of list reports experiments and mice. The Next control remains sticky within the dataset card. Search and selected-only filters do not change group shortcut scope or saved Global Exclusions.
