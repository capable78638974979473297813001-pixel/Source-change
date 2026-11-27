# Payroll source watch

GitHub Actions schedules the watch for **1:00 a.m. Eastern every day**. Open **Actions → Payroll source watch** for the run summary and downloadable report. A manual run is available from the same page. GitHub may queue scheduled runs past 1:00 a.m.

The source list comes from the payroll tax engine's federal, state, local, and territorial tax data, filing data, minimum-wage and garnishment data, and watcher registries. The pinned starter inventory was built from 400 engine files and contains 1,758 URLs. A live engine checkout refreshes the list and reports changed engine files and the Git diff since the last checked commit.

## Reports

- `report.md` shows every changed source, changes to linked documents, and failed, partial, or deferred checks.
- `report.json` lists all attempted sources, including unchanged sources and first captures, with the engine files that cite them.
- `changes/` holds before/after evidence and text diffs where possible. The captures compare response bytes, HTTP headers and redirects, rendered HTML, computed styles and layout, screenshots, and loaded resource hashes. PDFs, spreadsheets, and downloads are compared byte for byte. A rotating banner, timestamp, or tiny style change can appear in the report.
- The `watch-history` branch stores the last successful capture for each layer. A failed request keeps its earlier baseline for the next comparison. The first working capture of each source establishes a baseline.

The inventory retains original URLs and any alternate source listed in the engine. The monitor tries public HTTP and a standard Chromium browser. Pages that require a login, block automation, or cannot be reached are reported, even when an alternate is available. Linked documents are checked one level deep, with priority given to those least recently checked. The daily report lists any work deferred after the linked-document limit. A daily check only sees state available at capture time.

## Live payroll-engine access

In this repository's **Settings → Secrets and variables → Actions**, add a repository secret named `PAYROLL_ENGINE_TOKEN`. Use a fine-grained GitHub personal access token scoped only to `capable78638974979473297813001-pixel/payroll-tax-engine-` with **Contents: Read-only**. Without working access, the workflow uses the last available inventory and labels the comparison as offline. The optional `NYSENATE_API_KEY` Actions secret enables two New York Senate API sources.

The workflow reads the payroll engine and saves capture history in this repository. It does not edit engine rates.
