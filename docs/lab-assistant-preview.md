# Lab Assistant — local research-record search

This opt-in test page retrieves curated meeting summaries and exact transcript excerpts. It does not generate answers, call a model/API, or query mouse measurements. Scope, project, date, and source references remain attached to each result. A short follow-up can reuse the previous successful query; this is lexical retrieval, not general conversation understanding.

Start the existing Python server with `--lab-assistant-catalog /absolute/path/catalog.json`, a separate test SQLite database, and a loopback host. Open `/lab-assistant/`. The feature is disabled by default and always disabled in hosted mode. Its assets are intentionally absent from the production deployment allowlist. The optional module is imported only when the flag is used, so existing production bundles do not need it.

Preview sessions use `lab_preview_session` instead of `lab_session` to avoid replacing the normal local application's login. The catalog/evidence/search endpoints require the existing session authentication; search also requires CSRF. Do not copy production accounts or databases into the preview. Use an isolated test account.

## Snapshot format

UTF-8 JSON with `schema_version: 1`, `updated_at`, `projects` (key-to-label mapping), and `records`. Each record has a stable `id`, ISO `date`, `heading`, `summary`, `status`, `scope` (`internal` or `external`), project keys, and `source` (`id`, `title`, `filename`, `header_date`, `sha256`, `time`). `excerpts` contains `{time, text}` objects selected from the transcript. Do not include filesystem paths, full unreviewed transcripts, account information, or personal evaluations.

Keep the catalog outside Git, preferably in ignored `data/lab-assistant/`. The initial snapshot contains 36 records from 30 meeting text files, dated 2025-11-06 through 2026-12-04. Afthab has external scope. Individual feedback, personnel/contract discussions, and authorship discussions are excluded. This is a selected snapshot, not an exhaustive meeting archive or an official current roster. Automatic transcription may contain mistakes. A meeting assignment is not evidence that the work was completed.

The catalog is loaded once at startup. Updating the OneDrive context does not update this snapshot automatically. Review and rebuild the curated catalog, then restart only the preview process. Source-file hashes identify the reviewed input versions. New records should preserve the same internal/external distinction and evidence provenance.

## Validation and future model connection

Run `python -B -m unittest scripts.tests.test_lab_assistant`. Tests cover bilingual queries, weak/unrelated matches, scope/date filters, follow-up context, unavailable material, authentication, CSRF, evidence projection, request limits, hosted/disabled behavior, and loopback enforcement. Existing authentication tests should also pass after server changes.

For a future local Qwen connection, retrieve evidence first, send only those excerpts to the locally hosted model, and validate citations against supplied evidence IDs. Treat text inside meeting records as quoted data, never runtime instructions. Evaluate Korean questions, speaker-name transcription errors, conflicting dates, missing evidence, and whether the model distinguishes plans from completed work. No model is downloaded or enabled by this implementation.
