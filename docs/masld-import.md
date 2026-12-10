# MASLD experiment workbook import

In **Import → MASLD Workbook**, choose 1–10 `Exp N.xlsx` files and select **Analyze & preview**. Each file may be up to 10 MB; the batch limit is 20 MB. The existing database roster is authoritative. Register missing mice using META Data before retrying; the workbook importer does not create mice or infer identities from row order.

Uploading preserves the original bytes as a pending upload. Analysis does not change mice, metrics or measurements. The preview shows all extracted observations with pagination/search, and separates new numeric values, new explicit missing values, identical duplicates, conflicts and items requiring interpretation. Each observation exposes its source workbook, sheet, cell, original value, formula, number format and scale. The full JSON review includes every observation, source hash, issue and sheet coverage record.

Source coverage lists sheets with no extracted observations and numeric/formula cells not mapped as measurements. Those cells can include IDs, header numbers and dates: the count is not a count of lost measurements. Unsupported sheets, annotations and embedded images remain recoverable in the original XLSX; they are not automatically registered as new experimental categories or Gating images.

After reviewing coverage and held items, acknowledge the partial-import checkbox, enter a reason and select **Save validated new observations**. Only new validated values and explicit blanks are appended. Blank values remain NULL with a missing reason, never zero. Identical observations are skipped. Conflicting values, unknown IDs, uncertain dates/units, formulas, and flagged annotations are held; existing data is not overwritten. Held items can be retried by correcting the source or roster and uploading again. There is no override or guessed-value control in this version.

The known MASLD T Cell/Treg/Granulopoiesis Count definitions retain the project's previously confirmed cells/µL interpretation. Unknown Count panels remain held. qPCR fold-change units require an explicit source label. Excel percent formats are normalized to percentage points. Formula cached values are visible for review and never treated as validated measurements. Repeated observations retain all source locations; discordant values are held instead of silently assigning a new replicate.

Save re-extracts the selected files and recomputes comparison under a single database transaction. A signed review token binds the current roster, observation state, source hashes and parser version. Changed state requires a fresh preview. Owner/editor permissions, CSRF, existing upload quotas and serialized import processing apply. Original upload bytes are immutable; saved measurement audits and upload mappings record cell-level provenance. No schema migration is required.

Implementation: `scripts/imports/polish_masld.py` exposes an in-memory extractor shared with its CLI; `scripts/imports/masld.py` handles workbook validation, database comparison and commit; `static/masld.js` owns the bilingual preview. `/api/masld/review` and `/api/masld/import` use existing authenticated server routes. The deployment allowlist includes the new modules and asset, but deploying/restarting production is a separate action.

Regression coverage: `python -m unittest scripts.tests.test_masld scripts.tests.test_import_review scripts.tests.test_service scripts.tests.test_account_http scripts.tests.test_security_hardening`. Tests use disposable databases and generated workbook fixtures. Source workbooks and existing development/production databases are not modified by the tests.

## Mouse labels and condition notes (2026-12-09)

Histology/qPCR ID cells are normalized independently of their annotations. Integral numeric text, surrounding whitespace and leading zeroes resolve against the experiment-specific authoritative roster. The user confirmed that `29/tumor` in Exp 3, Liver Histology and genes!A17 means mouse 29 with a tumor condition note, **not** a separately sampled tumor tissue. In this sheet format `tumor`/`tumour` suffixes (slash or parentheses, case-insensitive) therefore map to the mouse while retaining `mouse_condition_note`, original ID, ID-cell coordinate and measurement-cell provenance. No automatic mouse exclusion is inferred.

Other suffix meanings, numeric/numeric IDs, missing/unknown IDs, ID formulas and red ID annotations remain held for review. These rows are surfaced as observations rather than silently skipped. A known annotation does not bypass formula, unit, value, experiment or duplicate/conflict validation. Source workbook bytes stay immutable; normalized IDs do not rewrite the originals. Parser version masld-3 invalidates earlier review tokens. Condition notes are preserved in import review and saved measurement provenance, not substituted for the mouse roster's manually maintained note.

Read-only verification against the uploaded Exp 3 source found exactly two newly saveable observations: mouse 29 PSR at C17 and HE at D17. Existing observations were not overwritten. Other pending conflicts and held items require their own review; this ID correction does not resolve them.

## Cross-experiment audit follow-through (2026-12-09)

Parser version `masld-4` finds the ID/Lab-ID columns in weight blocks instead of assuming B/C. All sequential blocks are extracted with source header and ID-cell coordinates. Contradictory full-date timelines are held, including apparently valid dates in the same timeline; yearless dates keep their literal `source-date:` label. Repeated dates with different values remain conflicts. No year or corrected date is guessed.

ITT/OGTT rows with numeric measurements or formulas but a blank ID are retained as held observations, independently for each side-by-side block. The absence of an ID never establishes correspondence by row order. Weight blocks stop at non-sample headers/notes. Misfiled roster aliases are reported against the authoritative experiment. Explicit tumor legends, including Excel theme colors, appear as condition-review issues with source coordinates and the current roster note; they do not automatically change notes, tissue identity or inclusion.

Read-only comparison against all ten uploaded experiment workbooks preserved the identity and value of every previously extracted source observation. The formerly skipped Exp9 weight/tissue and Exp5 glucose/test-day weight cells now appear in review. Their unresolved dates, IDs and units remain held. Source files are not rewritten.

### Absent Histology values

`scripts/maintenance/recover_histology.py` is an explicit, dry-run-by-default maintenance command, separate from normal deployment. It accepts only the SHA-256-pinned, previously confirmed `mouse info with histo mean.xlsx` and its `Sheet1` definition (Liver PSR/HE, percent). It validates existing mouse experiments and metric identities, skips identical values, and aborts on conflicts or a changed expected insertion count. Only absent numeric values are appended. Blank source cells stay in the recovery report, and `Sheet1_t120` is not used.

Apply requires `--apply --expected-new N --reason ...` as well as `--db` and `--upload-id`. Revalidation and inserts occur under one database write lock, with per-measurement source-cell provenance and audit events. Existing measurements, mouse metadata/exclusions, metric definitions and accounts are checked for preservation before commit. No schema migration, source rewriting, guessed ID mapping or automatic backup is performed.


## Confirmed Exp8 year correction — 2026-12-09

The source owner confirmed that the yearless tail after the 2026 marker belongs to 2026. MASLD v5 applies this only to the exact confirmed Exp 8.xlsx SHA256 and eight Body weight header cells Q43:U43 and E64:G64 in Metabolic Biochemical outcomes. Source bytes and displayed raw headers remain intact; each corrected observation carries original/corrected dates, source hash and confirmation provenance. Other files and changed workbook bytes still require review. The June–December 2025 block and explicit January 2026 dates remain unchanged.

`scripts/maintenance/repair_exp8_dates.py` defaults to read-only planning. Apply requires expected move/new counts and a reason; it rechecks the plan under a write lock, rejects manual changes or target collisions, preserves IDs/values while incrementing versions for moved dates, and audits each change. Only validated numeric source values are restored; source blanks and annotations remain held. It preserves roster, exclusions, users, metric definitions, unrelated measurements and immutable uploads. Repeating the operation adds or moves nothing.

## Confirmed Exp4 date correction (2026-12-09)

The source owner confirmed that `Metabolic Biochemical outcomes!P33` in Exp 4.xlsx is **2025-07-01**, not the stored `1900-01-28 12:00:00`. MASLD v6 normalizes only this exact header, original value and SHA256-pinned workbook. It retains immutable source bytes, original headers and correction provenance, and clears only the resulting date-timeline hold. Mouse ID mapping and all other validation still apply; this confirmation alone does not import the 290 held weight observations. Changed workbook bytes do not inherit this exception.

## Confirmed Exp9 decimal-date headers (2026-12-09)

MASLD v7 normalizes `Metabolic Biochemical outcomes!G4` (numeric `20.1`) to **2025-10-20** and `H4` (numeric `27.1`) to **2025-10-27**, as confirmed by the source owner. The rule requires the exact Exp9 source hash, cells and original values, with raw headers and correction provenance retained. The source owner subsequently confirmed L4 as **2025-11-24**, with R4 remaining **2026-01-05**. MASLD v8 corrects that exact original L4 value using the same source scope and records separate confirmation provenance. The year inversion hold is cleared; other yearless dates and repeated `13.4` conflicts remain held. No research observations are imported automatically by these preprocessing changes.

The user paused further date/data resolution after confirming L4: R51/E99 were entered twice in error and the recording owner is unavailable. Keep both source values and the conflict hold until that owner can confirm the correct observation; do not merge, average or assign a new date.


## Confirmed Exp8 gene symbol correction (2026-12-10)

MASLD v9 normalizes `Ilb1` to `Il1b` only for `Exp 8.xlsx`, SHA256
`e12bae2b013606295b43206681dc095390d193483aaac7ed197036d2ef8c58fd`,
`Liver Histology and genes!N8`, with the exact original header `Ilb1`.
The source owner confirmed this correction. Other files, cells and source versions
are unchanged. Original XLSX bytes and `source_header` remain intact; each affected
record carries `gene_symbol_correction` with original/canonical names, header cell,
source hash and confirmation reason. Parser version changes invalidate stale reviews.

Existing observations require the separate, dry-run-first
`scripts/maintenance/repair_exp8_gene.py`. It validates source cells, mouse identities,
values, missing reasons, record versions, full metric identity and target collisions.
Apply requires the reviewed count, plan token and reason; it replans under a write lock.
It relinks observations to the existing Liver Il1b / fold change metric without
changing observation IDs or values, increments their versions, adds measurement and
upload audit events, and removes only the now-unreferenced Ilb1 metric with an audit
snapshot. Original provenance and an upload correction history preserve the old label.
Conflicts abort the transaction; there is no averaging, overwrite or guessed value.
Other observations, source files, roster/exclusions, accounts and metric definitions
are checked for preservation. Verified retries are no-ops.

    python -m scripts.maintenance.repair_exp8_gene --db /path/to/lab.sqlite --upload-id UPLOAD_ID
    python -m scripts.maintenance.repair_exp8_gene --db /path/to/lab.sqlite --upload-id UPLOAD_ID --apply --expected-count 17 --expected-token REVIEWED_TOKEN --reason 'Source owner confirmed Exp8 Ilb1 is Il1b (2026-12-10)'
