# scope-compete-insights

A [Claude Code](https://docs.anthropic.com/en/docs/claude-code) skill that automates competitive security posture analysis from SCOPE/Cosmos structured stream (.ss) output.

## What it does

This skill walks you through an end-to-end workflow:

1. **Gather** — Collects parameters (stream URL, competitors, metrics, preferences)
2. **Acquire** — Downloads .ss data (MCP → Playwright+Edge → scope.exe → local file)
3. **Analyze** — Runs competitive queries on tabular data (pandas)
4. **Report** — Generates Markdown + DOCX reports with charts

## Installation

### 1. Install the skill into Claude Code

```bash
claude install-skill peymanrah/scope-compete-insights
```

Or manually: copy this repo's contents into your Claude Code project's skill directory.

### 2. Install Python dependencies

```bash
pip install pandas numpy matplotlib seaborn playwright python-docx
playwright install msedge
```

**Requirements:** Python 3.10+

## Usage

Once installed, the skill triggers automatically in Claude Code when you mention:
- Competitive analysis or security posture comparison
- SCOPE job results or .ss file analysis
- Competitor app installs (CrowdStrike, Google Security, Palo Alto, etc.)
- Downloading Cosmos output
- Generating competitive landscape reports

### Example prompts

```
I have a SCOPE job output at https://cosmos.example.com/streams/SecurityCompete/FinalResult.ss
— show me which CrowdStrike and Palo Alto products our users are installing vs Microsoft Defender.
```

```
I already have a CSV at FinalResult.csv with columns AppName, InstallCount, UserSegment, ReportDate.
Run the full competitive landscape analysis and generate a report for my director.
```

```
Check our scope output for any new Google or SentinelOne products that showed up in the last month.
The data is at https://internal.cosmos.net/streams/weekly_compete.ss
```

## Skill structure

```
SKILL.md              — Skill definition and workflow instructions
scripts/
  download_ss.py      — Data acquisition (Playwright + Edge auth)
  analyze_compete.py  — Competitive analysis queries (pandas)
  generate_report.py  — Report generation (matplotlib, python-docx)
assets/
  report_template.md  — Markdown report template
references/
  questions.md        — User interview questions
  query_templates.md  — Default analysis query definitions
  edge_auth_guide.md  — Playwright + Edge authentication guide
evals/
  evals.json          — Skill evaluation test cases
```

## Default competitors tracked

CrowdStrike, Google Security/Mandiant, Palo Alto Networks, SentinelOne, Sophos, Symantec/Broadcom, Carbon Black, Trend Micro, McAfee/Trellix, Fortinet, Check Point, Zscaler, Okta

(Customizable per analysis run)

## License

MIT
