---
name: scope-compete-insights
description: "Automate competitive security posture analysis from SCOPE/Cosmos job output (.ss structured streams). Use this skill whenever the user mentions competitive analysis, security posture comparison, CrowdStrike or Google Security telemetry, SCOPE job results, .ss file analysis, competitor app installs, downloading Cosmos output, security telemetry insights, or wants to generate competitive landscape newsletters and reports. Also trigger when users ask about what security products users are installing, competitor market share from telemetry, or automating SCOPE output analysis into executive readouts."
---

# Scope Compete Insights

Automates the end-to-end workflow of extracting competitive security posture insights from SCOPE/Cosmos structured stream output: gathering parameters from the user, acquiring data (MCP-first with Playwright/Edge fallback), running competitive analysis queries, and generating dual-format reports (Markdown + Word).

## Workflow Overview

```
Phase 1: GATHER    → Ask user for stream URL, competitors, metrics, preferences
Phase 2: ACQUIRE   → Download .ss data (MCP → Playwright+Edge → scope.exe → local file)
Phase 3: ANALYZE   → Run competitive queries on tabular data (pandas)
Phase 4: REPORT    → Generate Markdown + DOCX reports with plots
```

Always complete each phase before moving to the next. If a phase fails, report the error and suggest alternatives before proceeding.

---

## Phase 1: Information Gathering

Before doing any work, read `references/questions.md` and ask the user ALL required questions. Collect answers into a configuration that drives the remaining phases.

**Required parameters (must ask):**
1. **Stream URL** — The landing page URL where .ss streams are listed, OR a direct URL to a specific .ss file. The user provides this link.
2. **Competitor list** — Which security vendors to track. Default: CrowdStrike, Google Security/Mandiant, Palo Alto Networks, SentinelOne, Sophos, Symantec/Broadcom. Ask the user to confirm or modify.
3. **Telemetry metrics** — What to measure: app installs, user counts, app names, usage frequency, etc.

**Optional parameters (ask if not provided):**
4. **Time range** — Period to analyze (e.g., last 30 days, Q1 2026)
5. **Audience** — Executive, technical team, or data science (affects report detail level)
6. **Output format** — Default is both Markdown + DOCX. User can choose one or both.
7. **Cadence** — One-time or recurring analysis

Do NOT proceed to Phase 2 until you have at minimum: the stream URL and competitor list.

---

## Phase 2: Data Acquisition

Use a tiered fallback strategy. Try each tier in order; move to the next only if the current tier fails.

### Tier 1: MCP Server (try first)

Attempt to access the user-provided URL using any available MCP tools (WebFetch, or a Scope MCP if configured). If the MCP can retrieve the data directly — as CSV, TSV, or parseable text — save it to the project directory and skip to Phase 3.

If the MCP returns an authentication error, 404, or unparseable binary data, log the error and proceed to Tier 2.

### Tier 2: Playwright + Microsoft Edge (primary fallback)

Run the bundled download script:

```bash
python scripts/download_ss.py --url "<USER_URL>" --output "data/compete_data.csv" --cookies ".scope-compete-insights-cache/cookies.json"
```

**Run `--help` first** to see all options. The script:
- Launches Microsoft Edge (not Chrome) via Playwright's `channel="msedge"` option
- Checks for cached cookies (valid for 8 hours) to skip re-authentication
- If no valid cache, opens a headed browser for Microsoft SSO — the user completes login manually
- After auth, saves session state for future runs
- Navigates to the landing page, locates the .ss stream, and downloads it
- Attempts to convert .ss to CSV (via scope.exe if available, or TSV fallback)

Read `references/edge_auth_guide.md` for Edge-specific Playwright setup and troubleshooting.

**Prerequisites:** `pip install playwright && playwright install msedge`

### Tier 3: Scope.exe CLI

If scope.exe is available on PATH:

```bash
scope.exe export <STREAM_PATH> data/compete_data.csv
```

Check availability first: `where scope.exe` (Windows) or `which scope.exe`.

### Tier 4: Pre-existing local file

Ask the user if they already have a downloaded CSV/TSV file. If so, use it directly — set the file path and skip to Phase 3.

---

## Phase 3: Data Analysis

Run the bundled analysis script:

```bash
python scripts/analyze_compete.py --input "data/compete_data.csv" --competitors "CrowdStrike,Google Security,Palo Alto,SentinelOne,Sophos,Symantec" --output-dir "data/analysis"
```

**Run `--help` first** to see all options. The script:
- Auto-detects CSV/TSV delimiter and encoding
- Scans column headers to identify semantic fields (app name, install count, user segment, date, etc.)
- Runs the default competitive query set from `references/query_templates.md`
- Outputs `analysis_summary.json` (structured results for report generation) and per-query CSV files

If the column names don't match expected patterns, the script prints discovered columns and exits with a mapping prompt. In that case, help the user map columns by inspecting the CSV headers and re-running with explicit column mappings via `--column-map`.

Read `references/query_templates.md` for the full set of default queries and how to add custom ones.

---

## Phase 4: Report Generation

Run the bundled report script:

```bash
python scripts/generate_report.py --input "data/analysis/analysis_summary.json" --template "assets/report_template.md" --output "reports/" --format md,docx --plots-dir "reports/plots"
```

**Run `--help` first** to see all options. The script:
- Reads the analysis summary JSON
- Generates matplotlib/seaborn plots: bar chart (install counts), pie chart (market share), line chart (trends), heatmap (user segments)
- Renders a Markdown report using the template from `assets/report_template.md`
- Generates a DOCX version using python-docx with professional formatting
- Produces a 5-7 bullet executive summary auto-generated from top findings

**Prerequisites:** `pip install matplotlib seaborn pandas python-docx`

After report generation, present the user with:
1. The Markdown report path for quick review
2. The DOCX report path for distribution
3. The plots directory for individual chart access
4. A brief summary of key findings

---

## Scheduling (Optional)

SCOPE Studio does not provide a native scheduler. For recurring analysis:
- **Windows Task Scheduler:** Create a task that runs the full pipeline script
- **CI/CD pipeline:** Add the analysis as a scheduled workflow
- **Claude Code CronCreate:** If available, set up a recurring cron job

The skill can help the user configure any of these options if they want automated cadence.

---

## Error Handling

- **Auth failures:** If Playwright SSO fails, suggest the user check their Microsoft account access, VPN, or conditional access policies. Offer to retry with a fresh browser session (delete cookie cache).
- **Column mismatch:** If the CSV schema doesn't match expected patterns, print all column names and ask the user to identify which columns contain app names, install counts, etc.
- **Missing dependencies:** Before running any script, check that required Python packages are installed. If not, offer to install them.
- **Empty data:** If the downloaded file has no data rows, report this and ask the user to verify the stream URL and time range.
