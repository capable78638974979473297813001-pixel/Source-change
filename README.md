# Payroll source watch

Checks the official sources behind every US payroll tax rate, minimum wage and garnishment limit that the payroll tax engine uses, once a day, and reports what changed and what could not be read.

GitHub Actions runs the watch every day at **4:00 a.m. America/New_York**. Open **Issues** (label `source-watch`) for that day's report as a GitHub issue, or **Actions → Payroll source watch** for the run summary and downloadable artifact. A manual run is available from the Actions page.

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

## Detailed report of every run

After each capture, `scripts/run_report.py build` writes `run-report.md` and `run-report.json` into the run's artifact, and a short "What changed this run" block into the job summary. It answers, in plain language:

- **What changed on each source.** Changed sources are split into *content changed* (the page text or file differs), *markup only* (tags or whitespace moved, visible text identical) and *presentation, headers and resources only*. Each shows lines removed and added, the changed text itself, the dollar amounts and percentages that were removed or added, and links to the before/after files and diff. Binary files report their sizes.
- **How this run differs from the previous one.** Totals and per-area source health with changes, sources that started failing (**new**), kept failing, recovered, or dropped out of the report, the payroll engine commit moving, files changed, and the change in US coverage gaps. The previous report is `latest.json` on the capture history branch; a first run says there is nothing to compare with.
- **Paycheck impact, failures by cause and watch list changes** (linked documents added or removed, sources removed, deferred work).

Every run is kept. The history branch gets `runs/<year>/<date>-run<id>.md` for each run and `runs/INDEX.md`, a table of all runs (newest first) with changed, failed and partial counts and the one-line summary. `latest.md` and `latest.json` still hold the newest report. The same report is also posted as a GitHub issue labelled `source-watch`, titled with the America/New_York date and the headline (how many sources changed, failed or were partial), with a link to the Actions run. A report that does not fit in one issue body continues in comments. A retried job with the same run id updates that issue instead of opening another. The detailed report is built only from `report.json` and the run's evidence, so a public watcher publishes no engine file names. A problem while building the report or opening the issue never stops the capture history from being saved. Evidence links in an archived report point to `changes/` in that run's workflow artifact, which is kept for 90 days.

## How it avoids being blocked

- **Browser-grade HTTP.** Requests go through `curl_cffi`, which reproduces a real Chrome's TLS and HTTP/2 fingerprint (what WAFs such as Cloudflare, Akamai and CloudFront actually check, and why a plain Python client gets a 403 on `ssa.gov`, `dol.gov` or `courts.ca.gov`). When a site refuses one browser build, the next profile is tried (Chrome, Edge, an older Chrome, Firefox, Safari) and the profile that worked is remembered for that host. Plain `httpx` is the last HTTP client tried.
- **Warm-up and referrer.** A refusal is retried once after visiting the site's front page (cookies) with a `Referer` and same-origin headers; linked documents present the page that linked them.
- **Incomplete certificate chains.** Some agencies (for example `ilga.gov`) send only their own certificate. The watcher follows the certificate's "CA Issuers" (AIA) link, downloads the missing intermediate (public hosts only, size capped, never a root), and verifies against the public roots plus those intermediates. Certificate verification is never disabled (Chromium follows AIA links on its own).
- **Polite pacing.** At most two requests per host at a time, spaced by at least a second plus random jitter, and longer for code-library hosts. A 429, 5xx or block response doubles that host's delay, and `Retry-After` pauses the host. Sources are scheduled round-robin across hosts.
- **Fallback chain.** HTTP first, then Chromium for pages that fail or need rendering. Files that Chromium treats as downloads (PDFs, spreadsheets) are read from the download. Dead links, DNS failures and oversized files skip the browser.
- **Backoff and a second try.** Rate limits, server errors, timeouts and dropped connections are retried with exponential backoff and jitter. After the whole list has been read, every source that was blocked, overloaded or unreachable gets one more try after a cool-down, because WAF blocks and overload tend to come in bursts. Large files may keep downloading as long as bytes keep arriving (idle timeout, not a total timeout); files over 50 MB are fingerprinted instead of stored.
- **Stops hammering.** An interactive challenge is not retried with other profiles. After three bot challenges from one host in a run, further browser visits to that host are skipped. A host that did not answer three requests is not retried further this run. A hung browser page is abandoned after 75 seconds and the browser is restarted after repeated hangs, so one stuck page can never hold the run.
- **Resolver that survives bursts.** DNS checks run on a dedicated thread pool with retries, and a slow lookup is never remembered as a failure.
- **Safe by default.** Only public HTTP(S) destinations are fetched, including every redirect, every browser subresource and every certificate download. Reads are GET-only, and the encrypted history branch is unchanged.

### What counts as partial, failed or blocked

- **Readable** means the source's own document was captured over HTTP or in the browser and compared. When Chromium is blocked or one of its views fails (screenshot, challenge page) but the raw HTTP document was read, the source is still readable and is counted as **raw only** in the report; the raw bytes, headers, redirects and (when available) rendered layers are compared. Nothing is hidden: the notice is in `report.json`.
- **Partial** means a capture that was meant to include something and does not: a form download button that produced nothing, or layers that were present before and are missing for a reason other than a blocked browser.
- **Failed** is a source that could not be read at all, grouped by cause (blocked, dead link, DNS, timeout, server error, TLS, credentials).
- A site that serves an interactive challenge (CAPTCHA or Cloudflare managed challenge) from a hosted runner cannot be read; this watcher does not solve CAPTCHAs. To read such sites, add a repository secret `WATCH_PROXY_URL` containing an HTTP(S) proxy URL with an egress IP the site accepts, and the watcher uses it for both HTTP and Chromium.

## Official fallbacks for stale engine URLs

The payroll engine is read-only for this watcher, so engine citations that no longer work are mapped to their current official address in `scripts/source-overrides.json`:

```json
{"original": "https://law.justia.com/codes/missouri/2022/title-xxxvi/chapter-525/section-525-030/",
 "use": "https://revisor.mo.gov/main/OneSection.aspx?section=525.030",
 "kind": "official_mirror", "reason": "...", "verified": "2026-11-29", "expect": ["525.030", "garnish"]}
```

- `kind` is `official_mirror` (a third-party statute or code mirror such as Justia, American Legal, Municode, FindLaw, public.law or LegalConsumer, which sit behind Cloudflare managed challenges, replaced by the legislature, agency or city that publishes the same text), `moved` (the same document at a new address) or `replaced` (a retired page or form replaced by its successor).
- `inventory.py` swaps the URL in the watch list. The replacement inherits the engine files and categories that cited the original, and the original is kept under `supersedes`, so every report has an **Official fallbacks for stale engine citations** section listing the engine URL, the official URL being watched and when it was verified. When the engine stops citing an original, the inventory prints a warning that the rule can be deleted. Use `inventory.py --no-overrides` to watch the engine's URLs exactly as cited.
- Every rule needs `expect`: phrases (statute number, form name, heading) the official page must contain. `python scripts/verify_overrides.py` reads every replacement with the production capture stack and checks those phrases, so a redirect to a home page or the wrong document fails. It runs on a hosted runner in the `live-smoke` job.
- `scripts/supplemental.json` entries may carry `"coverage": {"area": "state pension withholding", "state": "DE"}` to fill a gap in the engine's state-keyed data (the engine lists DE, KS, OR and PA without an official citation).

URLs the engine writes with HTML-looking query parameters (`&paramList=`, `&sectionNum=`, `&section=`) are no longer corrupted into `¶mList`, `§ionNum` and `§ion` while the list is built.

## Live payroll-engine access

In this repository's **Settings → Secrets and variables → Actions**, add a repository secret named `PAYROLL_ENGINE_TOKEN`. Use a fine-grained GitHub personal access token scoped only to `capable78638974979473297813001-pixel/payroll-tax-engine-` with **Contents: Read-only**. For a public watcher also add `WATCH_STATE_KEY`, a random 32-byte key encoded as 64 hex characters. Keep the same key across runs so the workflow can open its encrypted history. Until live access is configured, the workflow checks the standalone public agency sources in `scripts/supplemental.json`. The optional `NYSENATE_API_KEY` Actions secret enables two New York Senate API sources; without it those two read the same sections on the public nysenate.gov website. The optional `WATCH_PROXY_URL` secret routes requests through a proxy.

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
