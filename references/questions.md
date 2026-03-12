# User Interview Questions

Ask these questions before starting the analysis workflow. Collect all **Required** answers before proceeding. Optional questions can be deferred or use defaults.

---

## Data Source (Required)

1. **Stream URL** — What is the URL where the .ss output files are hosted?
   - This can be a landing page listing multiple streams, or a direct link to a specific .ss file.
   - Example: `https://cosmos.azure.com/my-vc/streams/SecurityCompete/FinalResult.ss`
   - Follow-up: Is this a Cosmos portal URL, an ADLA job output URL, or another web service?

2. **Table/Stream Name** — What is the name of the specific table or structured stream to analyze?
   - If the landing page lists multiple streams, which one contains the competitive posture data?
   - Example: `FinalResult.ss`, `SecurityCompete_Weekly.ss`

3. **Data Format** — Do you already have the data downloaded as a local CSV or TSV file?
   - If yes: provide the file path and skip data acquisition.
   - If no: we'll download it via MCP or Playwright.

---

## Authentication (Required if downloading)

4. **Account Type** — Which Microsoft account do you use to access this data?
   - Work/school (Azure AD) or personal Microsoft account?
   - Is MFA (multi-factor authentication) required? (Almost always yes for corporate accounts)

5. **Browser Preference** — We'll use Microsoft Edge for authentication (not Chrome). Is Edge installed on this machine?
   - If not, we can install the Playwright Edge channel: `playwright install msedge`

6. **Existing Credentials** — Do you have any existing authentication tokens, cookies, or API keys for this data source?
   - If you've previously authenticated in Edge, we may be able to reuse that session.

---

## Analysis Parameters (Required)

7. **Competitor List** — Which security vendors should we track?
   - **Defaults:** CrowdStrike, Google Security/Mandiant, Palo Alto Networks, SentinelOne, Sophos, Symantec/Broadcom
   - Add or remove any? Are there specific product names or package identifiers?
   - Examples of specific products: CrowdStrike Falcon, Google Chronicle, Palo Alto Cortex XDR

8. **Telemetry Metrics** — What measurements matter most?
   - App installation counts
   - Unique user counts
   - App names / package identifiers
   - Usage frequency / active usage
   - Churn / uninstall rates
   - Other: ___

9. **Column Identification** — Do you know which columns in the data contain:
   - App name or product name?
   - Install/user count?
   - Date/timestamp?
   - User segment or category?
   - If unsure, we'll auto-detect from the CSV headers.

---

## Output Preferences (Optional — defaults provided)

10. **Report Format** — What output format do you prefer?
    - **Default:** Both Markdown (.md) and Word document (.docx)
    - Options: Markdown only, DOCX only, both, HTML dashboard

11. **Audience** — Who will read this report?
    - **Executive** — High-level summary, key metrics, strategic implications
    - **Technical team** — Detailed data, methodology notes, raw query results
    - **Data science** — Statistical analysis, confidence intervals, data quality notes
    - **Default:** Executive level

12. **Visualizations** — What types of charts should we include?
    - **Default:** Bar chart (install counts), pie chart (market share), trend line (over time), heatmap (segments)
    - Any specific chart types or metrics to visualize?

13. **Raw Data** — Should the report include raw data tables, or just summaries?
    - **Default:** Summaries with top-10 tables; full data available as separate CSV exports

---

## Scheduling (Optional)

14. **Cadence** — How often should this analysis run?
    - One-time (default)
    - Weekly
    - Biweekly
    - Monthly
    - Custom: ___

15. **Distribution** — Where should finished reports go?
    - Local project directory (default)
    - Shared network drive
    - Email distribution list
    - SharePoint/Teams channel
