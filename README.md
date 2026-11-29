# Payroll source watch

Checks the official sources behind every US payroll tax rate, minimum wage and garnishment limit that the payroll tax engine uses, once a day, and reports what changed and what could not be read.

GitHub Actions runs the watch every day at **4:00 a.m. America/New_York**. Open **Actions → Payroll source watch** for the run summary and downloadable report. A manual run is available from the same page.

## When it runs

GitHub evaluates `schedule` crons in UTC with no daylight saving time, so one cron cannot mean "4 a.m. Eastern" all year. The workflow instead:

- fires at **08:00 UTC** (4 a.m. EDT) and **09:00 UTC** (4 a.m. EST), plus catch-up triggers at 10:30, 12:30, 14:30, 16:30 and 19:30 UTC;
- starts with a small `gate` job (`scripts/schedule_gate.py`) that skips any trigger before 4:00 a.m. Eastern or after today's capture has finished, so exactly one trigger per day does the work;
- reads the finish time of the last capture from the capture-history branches, so a manual run before 4 a.m. never counts as today's capture, and a failed run is retried by the next trigger the same day.

GitHub can deliver scheduled triggers hours late, or drop them (the engine repository's own scheduled runs show delays of eight hours or more). The catch-up triggers make sure a late day still gets captured, and every report states how many minutes after 4:00 a.m. the run actually started. For a hard 4:00 a.m. start, point any external scheduler at the repository and send this at 4:00 a.m. Eastern; it is gated the same way (add `"force": true` to the payload to bypass the gate):

```
curl -X POST -H "Authorization: Bearer $TOKEN" -H "Accept: application/vnd.github+json" \
  https://api.github.com/repos/capable78638974979473297813001-pixel/source-change/dispatches \
  -d '{"event_type":"source-watch"}'
```

GitHub also disables scheduled workflows in a public repository after 60 days without repository activity. The daily capture commits count as activity.

## What it watches

The source list comes from the payroll tax engine: the federal, state, local and territorial tax data, filing data, minimum-wage and garnishment data, the watcher registries, the engine's payroll code that cites official sources (backup withholding, paid-leave programs, retirement and wage thresholds), and the local-tax evidence baseline. Citations written without a scheme in prose (`tax.ny.gov/bus/mctmt/emp.htm`) are included. Vendor, payment, font and test-fixture links are not. A live engine checkout refreshes the list and reports how many engine files changed since the last checked commit. Detailed file mappings and engine diffs are available only when the watcher runs in a private repository.

Every report includes **US source coverage**, which audits the engine's data against the 50 states, DC and the five territories: state and territory tax-rate files, state and territory minimum wage files, federal tax, minimum wage, garnishment and IRS levy files, local and employer-threshold files, and the state-keyed garnishment and pension files. Any jurisdiction or data file with no official source is listed.

When the engine is unavailable the watcher falls back to the standalone federal, state and local references in `scripts/supplemental.json`.

## Reports

**Official source health** shows, for tax rates, minimum wage and garnishments, how many sources were readable, partial or failed and why. Failures are grouped by cause: blocked by bot protection, rate limited, dead or moved link, server error, timeout, DNS, TLS, connection, oversized, empty or credentials missing.

**Paycheck impact** lists discrepancies the official source confirms twice for a paycheck dated today in Eastern time. Future effective dates and numeric changes that still need review appear on separate lines. This uses the payroll engine's existing state and local verification rules and checks the federal Social Security wage base, Social Security and Medicare rates, the additional Medicare rate and threshold, backup withholding, federal minimum wage and ordinary garnishment limits. Other changed payroll documents, including PDFs, Excel (`.xls`, `.xlsx`) and CSV files, are reviewed for changed dollar amounts, percentages, minimum-wage multiples and, for spreadsheets, changed cell values. Failed and unconfirmed comparisons are counted so a report can show gaps in verification.

The impact check uses read-only payroll access. Before publishing, the workflow verifies that the tracked files and commits in both checkouts stayed unchanged. It saves reports and snapshots only to the capture history branches. The full report still includes styling, headings, text, and all other source changes. In the public repository, impact reports include official values and source links, with engine file details available in a private watcher.

- `report.md` shows every changed source, changes to linked documents, and failed, partial, or deferred checks.
- `report.json` lists the checks and their results. For a public watcher linked to a private engine, unchanged and baseline checks are counted without publishing the full engine-derived inventory.
- `changes/` holds before/after evidence and text diffs where possible. The captures compare response bytes, HTTP headers and redirects, rendered HTML, computed styles and layout, screenshots, and loaded resource hashes. PDFs, spreadsheets, and downloads are compared byte for byte. A rotating banner, timestamp, or tiny style change can appear in the report.
- The history branch stores the last successful capture for each layer. Baselines from a private engine are encrypted when the watcher repository is public. A failed request keeps its earlier baseline for the next comparison. The first working capture of each source establishes a baseline.

The inventory retains original URLs and any alternate source listed in the engine. A page is partial only when its own content could not be captured completely. Failed subresources (trackers, fonts, blocked images) are counted as notices in `report.json` and do not downgrade a check. Linked documents are checked one level deep, with priority given to those least recently checked. The daily report lists any work deferred after the linked-document limit or the 200-minute reading budget. A daily check only sees state available at capture time.

## How it avoids being blocked

- **Polite pacing.** At most two requests per host at a time, spaced by at least a second plus random jitter, and longer for code-library hosts. A 429, 5xx or block response doubles that host's delay, and `Retry-After` pauses the host.
- **Browser-realistic requests.** Plain requests use HTTP/2 and a current desktop Chrome header set instead of a monitor user agent, which several agencies reject outright. The browser is Chromium in its modern headless mode with a normal user agent, locale and time zone and no automation flags.
- **Fallback chain.** HTTP first, then Chromium for pages that fail or need rendering. Files that Chromium treats as downloads (PDFs, spreadsheets) are read from the download. Dead links, DNS failures and oversized files skip the browser.
- **Backoff.** Rate limits, server errors and dropped connections are retried with exponential backoff and jitter, up to three attempts.
- **Stops hammering.** After three bot challenges from one host in a run, further browser visits to that host are skipped and reported as blocked.
- **Resolver that survives bursts.** DNS checks run on a dedicated thread pool with retries, and a slow lookup is never remembered as a failure. Previously a burst of lookups could mark irs.gov and dol.gov unreachable for the entire run.
- **Safe by default.** Only public HTTP(S) destinations are fetched, including every redirect and every browser subresource.

A site that serves an interactive challenge (a CAPTCHA or Cloudflare managed challenge) cannot be read from a hosted runner and is reported as blocked with the page's address. This watcher does not solve CAPTCHAs. To read such sites, add a repository secret `WATCH_PROXY_URL` containing an HTTP(S) proxy URL with an egress IP the site accepts, and the watcher uses it for both HTTP and Chromium. Dead links and unreadable sources belong in the engine's data files, not here.

## Live payroll-engine access

In this repository's **Settings → Secrets and variables → Actions**, add a repository secret named `PAYROLL_ENGINE_TOKEN`. Use a fine-grained GitHub personal access token scoped only to `capable78638974979473297813001-pixel/payroll-tax-engine-` with **Contents: Read-only**. For a public watcher also add `WATCH_STATE_KEY`, a random 32-byte key encoded as 64 hex characters. Keep the same key across runs so the workflow can open its encrypted history. Until live access is configured, the workflow checks the standalone public agency sources in `scripts/supplemental.json`. The optional `NYSENATE_API_KEY` Actions secret enables two New York Senate API sources. The optional `WATCH_PROXY_URL` secret routes requests through a proxy.

The workflow reads the payroll engine and saves capture history in this repository. It does not edit engine rates.

## Capture history

The history branch is saved by `scripts/state_push.py` in bounded batches (300 files or 24 MB each) with exponential-backoff retries, and the index is pushed last so every intermediate state is consistent. A single large push is what previously failed with an HTTP 500 from GitHub and lost the run's history.

## Tests

```
python -m pip install -r requirements.txt
python -m playwright install chromium
python -m unittest discover -s tests -v
```

The browser tests need Chromium and skip themselves when it is missing. Set `ENGINE_PATH` to a payroll-tax-engine checkout to also audit that engine's real data for US coverage. `.github/workflows/tests.yml` runs everything on every pull request and push, then makes a non-blocking live smoke check of 56 previously blocked or failed official sources from a GitHub-hosted runner (`python scripts/smoke.py --sample scripts/smoke-sample.json`).
