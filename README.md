# Payroll source watch

GitHub Actions schedules the watch for **4:00 a.m. Eastern every day**. Open **Actions → Payroll source watch** for the run summary and downloadable report. A manual run is available from the same page. GitHub may queue scheduled runs past 1:00 a.m.

The source list comes from the payroll tax engine's federal, state, local, and territorial tax data, filing data, minimum-wage and garnishment data, and watcher registries. A live engine checkout refreshes the list and reports how many engine files changed since the last checked commit. Detailed file mappings and engine diffs are available only when the watcher runs in a private repository.

## Reports

**Paycheck impact** lists discrepancies the official source confirms twice for a paycheck dated today in Eastern time. Future effective dates and numeric changes that still need review appear on separate lines. This uses the payroll engine's existing state and local verification rules and checks the federal Social Security wage base, minimum wage, and ordinary garnishment limits. Other changed payroll documents are reviewed for changed dollar amounts, percentages, and minimum-wage multiples. Failed and unconfirmed comparisons are counted so a report can show gaps in verification.

The impact check uses read-only payroll access. Before publishing, the workflow verifies that the tracked files and commits in both checkouts stayed unchanged. It saves reports and snapshots only to the capture history branches. The full report still includes styling, headings, text, and all other source changes. In the public repository, impact reports include official values and source links, with engine file details available in a private watcher.

- `report.md` shows every changed source, changes to linked documents, and failed, partial, or deferred checks.
- `report.json` lists the checks and their results. For a public watcher linked to a private engine, unchanged and baseline checks are counted without publishing the full engine-derived inventory.
- `changes/` holds before/after evidence and text diffs where possible. The captures compare response bytes, HTTP headers and redirects, rendered HTML, computed styles and layout, screenshots, and loaded resource hashes. PDFs, spreadsheets, and downloads are compared byte for byte. A rotating banner, timestamp, or tiny style change can appear in the report.
- The history branch stores the last successful capture for each layer. Baselines from a private engine are encrypted when the watcher repository is public. A failed request keeps its earlier baseline for the next comparison. The first working capture of each source establishes a baseline.

The inventory retains original URLs and any alternate source listed in the engine. The monitor tries public HTTP and a standard Chromium browser. Pages that require a login, block automation, or cannot be reached are reported, even when an alternate is available. Linked documents are checked one level deep, with priority given to those least recently checked. The daily report lists any work deferred after the linked-document limit. A daily check only sees state available at capture time.

## Live payroll-engine access

In this repository's **Settings → Secrets and variables → Actions**, add a repository secret named `PAYROLL_ENGINE_TOKEN`. Use a fine-grained GitHub personal access token scoped only to `capable78638974979473297813001-pixel/payroll-tax-engine-` with **Contents: Read-only**. For a public watcher also add `WATCH_STATE_KEY`, a random 32-byte key encoded as 64 hex characters. Keep the same key across runs so the workflow can open its encrypted history. Until live access is configured, the workflow checks the standalone public agency sources in `scripts/supplemental.json`. The optional `NYSENATE_API_KEY` Actions secret enables two New York Senate API sources.

The workflow reads the payroll engine and saves capture history in this repository. It does not edit engine rates.
