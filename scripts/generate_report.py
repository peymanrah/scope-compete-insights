#!/usr/bin/env python3
"""
generate_report.py — Generate competitive insights reports with plots.

Reads analysis_summary.json, generates matplotlib/seaborn charts, and renders
both Markdown and DOCX reports.

Usage:
  python generate_report.py --input data/analysis/analysis_summary.json --output reports/ --format md,docx
  python generate_report.py --input data/analysis/analysis_summary.json --output reports/ --format md --template assets/report_template.md
  python generate_report.py --help
"""

import argparse
import json
import os
import re
import sys
from datetime import datetime

# Optional imports — graceful degradation
try:
    import matplotlib
    matplotlib.use("Agg")  # Non-interactive backend
    import matplotlib.pyplot as plt
    import matplotlib.ticker as ticker
    HAS_MATPLOTLIB = True
except ImportError:
    HAS_MATPLOTLIB = False

try:
    import seaborn as sns
    HAS_SEABORN = True
except ImportError:
    HAS_SEABORN = False

try:
    from docx import Document
    from docx.shared import Inches, Pt
    from docx.enum.text import WD_ALIGN_PARAGRAPH
    HAS_DOCX = True
except ImportError:
    HAS_DOCX = False


def parse_args():
    parser = argparse.ArgumentParser(
        description="Generate competitive insights reports with visualizations.",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Examples:
  # Generate both Markdown and DOCX
  python generate_report.py --input data/analysis/analysis_summary.json --output reports/ --format md,docx

  # Markdown only with custom template
  python generate_report.py --input data/analysis/analysis_summary.json --output reports/ --format md --template custom_template.md

  # DOCX only
  python generate_report.py --input data/analysis/analysis_summary.json --output reports/ --format docx

  # Custom plots directory
  python generate_report.py --input data/analysis/analysis_summary.json --output reports/ --plots-dir reports/charts
        """,
    )
    parser.add_argument("--input", type=str, required=True, help="Path to analysis_summary.json")
    parser.add_argument("--output", type=str, default="reports", help="Output directory for reports")
    parser.add_argument("--format", type=str, default="md,docx", help="Output formats: md, docx, or md,docx (default: md,docx)")
    parser.add_argument("--template", type=str, help="Path to Markdown report template (optional)")
    parser.add_argument("--plots-dir", type=str, help="Directory for plot PNGs (default: <output>/plots)")
    parser.add_argument("--title", type=str, default="Competitive Security Posture Report", help="Report title")
    return parser.parse_args()


def generate_plots(results, plots_dir):
    """Generate all visualization plots."""
    if not HAS_MATPLOTLIB:
        print("[Plots] matplotlib not installed — skipping plots")
        print("[Plots] Install with: pip install matplotlib seaborn")
        return {}

    os.makedirs(plots_dir, exist_ok=True)
    if HAS_SEABORN:
        sns.set_theme(style="whitegrid", palette="husl")

    plots = {}

    # Plot 1: Install counts bar chart
    if "competitor_installs" in results and isinstance(results["competitor_installs"], dict):
        data = results["competitor_installs"]
        if data:
            fig, ax = plt.subplots(figsize=(10, 6))
            names = list(data.keys())
            values = list(data.values())
            colors = sns.color_palette("husl", len(names)) if HAS_SEABORN else None
            bars = ax.barh(names, values, color=colors)
            ax.set_xlabel("Installations")
            ax.set_title("Competitor Security Product Installations")
            ax.xaxis.set_major_formatter(ticker.FuncFormatter(lambda x, _: f"{x:,.0f}"))
            ax.invert_yaxis()
            plt.tight_layout()
            path = os.path.join(plots_dir, "install_counts.png")
            fig.savefig(path, dpi=150, bbox_inches="tight")
            plt.close(fig)
            plots["install_counts"] = path
            print(f"[Plots] Saved: {path}")

    # Plot 2: Market share pie chart
    if "competitor_market_share" in results and isinstance(results["competitor_market_share"], dict):
        data = results["competitor_market_share"]
        if data:
            fig, ax = plt.subplots(figsize=(8, 8))
            names = list(data.keys())
            values = list(data.values())
            colors = sns.color_palette("husl", len(names)) if HAS_SEABORN else None
            wedges, texts, autotexts = ax.pie(
                values, labels=names, autopct="%1.1f%%", colors=colors,
                startangle=90, pctdistance=0.85
            )
            for text in autotexts:
                text.set_fontsize(9)
            ax.set_title("Competitor Market Share")
            plt.tight_layout()
            path = os.path.join(plots_dir, "market_share.png")
            fig.savefig(path, dpi=150, bbox_inches="tight")
            plt.close(fig)
            plots["market_share"] = path
            print(f"[Plots] Saved: {path}")

    # Plot 3: Trends line chart
    if "install_trends" in results and isinstance(results["install_trends"], list) and results["install_trends"]:
        try:
            import pandas as pd
            trends_df = pd.DataFrame(results["install_trends"])
            if "_period" in trends_df.columns and "_competitor" in trends_df.columns:
                fig, ax = plt.subplots(figsize=(12, 6))
                value_col = [c for c in trends_df.columns if c not in ("_period", "_competitor")][0]
                for comp in trends_df["_competitor"].unique():
                    comp_data = trends_df[trends_df["_competitor"] == comp]
                    ax.plot(comp_data["_period"], comp_data[value_col], marker="o", label=comp)
                ax.set_xlabel("Period")
                ax.set_ylabel("Installations")
                ax.set_title("Installation Trends Over Time")
                ax.legend(bbox_to_anchor=(1.05, 1), loc="upper left")
                plt.xticks(rotation=45, ha="right")
                plt.tight_layout()
                path = os.path.join(plots_dir, "install_trends.png")
                fig.savefig(path, dpi=150, bbox_inches="tight")
                plt.close(fig)
                plots["install_trends"] = path
                print(f"[Plots] Saved: {path}")
        except Exception as e:
            print(f"[Plots] Could not generate trends chart: {e}")

    # Plot 4: Category breakdown
    if "category_breakdown" in results and isinstance(results["category_breakdown"], list):
        data = results["category_breakdown"]
        if data:
            fig, ax = plt.subplots(figsize=(10, 6))
            categories = [d.get("category", d.get("_category", "?")) for d in data]
            values = [d.get("total_installs", d.get("count", 0)) for d in data]
            colors = sns.color_palette("husl", len(categories)) if HAS_SEABORN else None
            ax.barh(categories, values, color=colors)
            ax.set_xlabel("Total Installs")
            ax.set_title("Security Product Categories")
            ax.xaxis.set_major_formatter(ticker.FuncFormatter(lambda x, _: f"{x:,.0f}"))
            ax.invert_yaxis()
            plt.tight_layout()
            path = os.path.join(plots_dir, "category_breakdown.png")
            fig.savefig(path, dpi=150, bbox_inches="tight")
            plt.close(fig)
            plots["category_breakdown"] = path
            print(f"[Plots] Saved: {path}")

    # Plot 5: Segment heatmap
    if "segment_breakdown" in results and isinstance(results["segment_breakdown"], dict) and results["segment_breakdown"] != "No segment column available":
        try:
            import pandas as pd
            seg_df = pd.DataFrame(results["segment_breakdown"])
            if not seg_df.empty and HAS_SEABORN:
                fig, ax = plt.subplots(figsize=(12, 8))
                sns.heatmap(seg_df, annot=True, fmt=",.0f", cmap="YlOrRd", ax=ax)
                ax.set_title("Competitor Installs by User Segment")
                plt.tight_layout()
                path = os.path.join(plots_dir, "segment_heatmap.png")
                fig.savefig(path, dpi=150, bbox_inches="tight")
                plt.close(fig)
                plots["segment_heatmap"] = path
                print(f"[Plots] Saved: {path}")
        except Exception as e:
            print(f"[Plots] Could not generate segment heatmap: {e}")

    # Plot 6: Microsoft vs competitors
    if "ms_vs_competitors" in results and isinstance(results["ms_vs_competitors"], dict):
        data = results["ms_vs_competitors"]
        if data:
            fig, ax = plt.subplots(figsize=(10, 6))
            names = list(data.keys())
            values = list(data.values())
            colors = ["#0078D4" if n == "Microsoft" else "#E0E0E0" for n in names]  # MS blue vs gray
            if HAS_SEABORN:
                other_colors = sns.color_palette("husl", len(names) - 1)
                colors = ["#0078D4" if n == "Microsoft" else other_colors.pop(0) for n in names]
            bars = ax.barh(names, values, color=colors)
            ax.set_xlabel("Installations")
            ax.set_title("Microsoft vs Competitors")
            ax.xaxis.set_major_formatter(ticker.FuncFormatter(lambda x, _: f"{x:,.0f}"))
            ax.invert_yaxis()
            plt.tight_layout()
            path = os.path.join(plots_dir, "ms_vs_competitors.png")
            fig.savefig(path, dpi=150, bbox_inches="tight")
            plt.close(fig)
            plots["ms_vs_competitors"] = path
            print(f"[Plots] Saved: {path}")

    return plots


def generate_executive_summary(results):
    """Auto-generate 5-7 bullet executive summary from results."""
    bullets = []

    # Top competitor
    installs = results.get("competitor_installs", {})
    if installs:
        top = max(installs.items(), key=lambda x: x[1])
        total = sum(installs.values())
        bullets.append(f"**{top[0]}** leads competitor installs with {top[1]:,.0f} installations ({top[1]/total*100:.1f}% of competitor market share).")

    # Number of competitors detected
    metadata = results.get("metadata", {})
    found = metadata.get("competitors_found", [])
    if found:
        bullets.append(f"**{len(found)} competitor vendors** detected across {metadata.get('compete_rows', '?'):,} telemetry records.")

    # Market share summary
    share = results.get("competitor_market_share", {})
    if share:
        top3 = sorted(share.items(), key=lambda x: -x[1])[:3]
        names = ", ".join(f"{n} ({v}%)" for n, v in top3)
        bullets.append(f"Top 3 by market share: {names}.")

    # Category insight
    categories = results.get("category_breakdown", [])
    if isinstance(categories, list) and categories:
        top_cat = categories[0]
        cat_name = top_cat.get("category", top_cat.get("_category", "Unknown"))
        bullets.append(f"**{cat_name}** is the most contested security category by competitor products.")

    # Microsoft comparison
    ms_data = results.get("ms_vs_competitors", {})
    if "Microsoft" in ms_data and len(ms_data) > 1:
        ms_val = ms_data["Microsoft"]
        comp_vals = {k: v for k, v in ms_data.items() if k != "Microsoft"}
        if comp_vals:
            top_comp = max(comp_vals.items(), key=lambda x: x[1])
            if ms_val > top_comp[1]:
                bullets.append(f"Microsoft leads the nearest competitor ({top_comp[0]}) by {ms_val - top_comp[1]:,.0f} installations.")
            else:
                bullets.append(f"**{top_comp[0]}** exceeds Microsoft by {top_comp[1] - ms_val:,.0f} installations — a competitive gap to address.")

    # Top app
    top_apps = results.get("top_competitor_apps", [])
    if top_apps:
        app = top_apps[0]
        bullets.append(f"Most installed competitor product: **{app.get('app', '?')}** ({app.get('competitor', '?')}) with {app.get('installs', app.get('count', '?')):,.0f} installs.")

    # Data coverage
    total_rows = metadata.get("total_rows", 0)
    if total_rows:
        bullets.append(f"Analysis based on **{total_rows:,} total records** from SCOPE telemetry output.")

    return bullets[:7]  # Cap at 7 bullets


def render_markdown(results, plots, template_path, output_path, title):
    """Render the Markdown report."""
    # Load template or use default structure
    if template_path and os.path.exists(template_path):
        with open(template_path, "r", encoding="utf-8") as f:
            template = f.read()
    else:
        template = None

    # Generate content pieces
    exec_summary = generate_executive_summary(results)
    metadata = results.get("metadata", {})
    installs = results.get("competitor_installs", {})
    share = results.get("competitor_market_share", {})
    top_apps = results.get("top_competitor_apps", [])

    plots_rel = {k: os.path.basename(v) for k, v in plots.items()}

    if template:
        # Fill template placeholders
        content = template
        replacements = {
            "{{date}}": datetime.now().strftime("%Y-%m-%d"),
            "{{stream_url}}": metadata.get("columns_used", {}).get("source", "SCOPE structured stream"),
            "{{stream_name}}": "Competitive Security Posture Data",
            "{{time_range}}": "See data source",
            "{{competitor_list}}": ", ".join(metadata.get("competitors_found", [])),
            "{{executive_summary}}": "\n".join(f"- {b}" for b in exec_summary),
            "{{plots_dir}}": "plots",
            "{{total_rows}}": f"{metadata.get('total_rows', 'N/A'):,}",
            "{{columns_used}}": ", ".join(f"{k}={v}" for k, v in metadata.get("columns_used", {}).items()),
        }

        # Market share table
        share_rows = "\n".join(f"| {k} | {installs.get(k, 0):,.0f} | {v}% |" for k, v in share.items())
        replacements["{{market_share_table}}"] = share_rows
        replacements["{{market_share_narrative}}"] = f"Analysis of {len(share)} competitor vendors in the security product landscape."

        # Top apps table
        app_rows = "\n".join(
            f"| {i+1} | {a.get('app', '?')} | {a.get('competitor', '?')} | {a.get('installs', a.get('count', '?')):,.0f} |"
            for i, a in enumerate(top_apps[:10])
        )
        replacements["{{top_apps_table}}"] = app_rows
        replacements["{{install_counts_narrative}}"] = f"Top {min(10, len(top_apps))} competitor products by installation count."

        # Fill remaining placeholders with defaults
        for key in re.findall(r"\{\{(\w+)\}\}", content):
            placeholder = "{{" + key + "}}"
            if placeholder not in replacements:
                replacements[placeholder] = f"*Data not available for {key}*"

        for placeholder, value in replacements.items():
            content = content.replace(placeholder, str(value))
    else:
        # Build report from scratch
        lines = [f"# {title}", ""]
        lines.append(f"**Generated:** {datetime.now().strftime('%Y-%m-%d %H:%M')}")
        lines.append(f"**Records Analyzed:** {metadata.get('total_rows', 'N/A'):,}")
        lines.append(f"**Competitors Found:** {', '.join(metadata.get('competitors_found', []))}")
        lines.append("")

        lines.append("## Executive Summary")
        lines.append("")
        for bullet in exec_summary:
            lines.append(f"- {bullet}")
        lines.append("")

        if "install_counts" in plots:
            lines.append("## Installation Counts")
            lines.append(f"![Install Counts](plots/{plots_rel['install_counts']})")
            lines.append("")

        if "market_share" in plots:
            lines.append("## Market Share")
            lines.append(f"![Market Share](plots/{plots_rel['market_share']})")
            lines.append("")

        if installs:
            lines.append("| Competitor | Installs | Share |")
            lines.append("|-----------|----------|-------|")
            for comp, count in installs.items():
                pct = share.get(comp, 0)
                lines.append(f"| {comp} | {count:,.0f} | {pct}% |")
            lines.append("")

        if top_apps:
            lines.append("## Top Competitor Products")
            lines.append("| Rank | App | Competitor | Installs |")
            lines.append("|------|-----|-----------|----------|")
            for i, app in enumerate(top_apps[:15]):
                lines.append(f"| {i+1} | {app.get('app', '?')} | {app.get('competitor', '?')} | {app.get('installs', app.get('count', '?')):,.0f} |")
            lines.append("")

        if "install_trends" in plots:
            lines.append("## Trends")
            lines.append(f"![Trends](plots/{plots_rel['install_trends']})")
            lines.append("")

        if "category_breakdown" in plots:
            lines.append("## Security Categories")
            lines.append(f"![Categories](plots/{plots_rel['category_breakdown']})")
            lines.append("")

        if "ms_vs_competitors" in plots:
            lines.append("## Microsoft vs Competitors")
            lines.append(f"![Microsoft vs Competitors](plots/{plots_rel['ms_vs_competitors']})")
            lines.append("")

        lines.append("---")
        lines.append("*Auto-generated by scope-compete-insights skill.*")
        content = "\n".join(lines)

    with open(output_path, "w", encoding="utf-8") as f:
        f.write(content)
    print(f"[Report] Markdown saved: {output_path}")


def generate_docx(results, plots, output_path, title):
    """Generate a Word document report."""
    if not HAS_DOCX:
        print("[Report] python-docx not installed — skipping DOCX generation")
        print("[Report] Install with: pip install python-docx")
        return

    doc = Document()

    # Title
    heading = doc.add_heading(title, level=0)
    heading.alignment = WD_ALIGN_PARAGRAPH.CENTER

    # Metadata
    metadata = results.get("metadata", {})
    doc.add_paragraph(f"Generated: {datetime.now().strftime('%Y-%m-%d %H:%M')}")
    doc.add_paragraph(f"Records Analyzed: {metadata.get('total_rows', 'N/A'):,}")
    doc.add_paragraph(f"Competitors: {', '.join(metadata.get('competitors_found', []))}")

    # Executive Summary
    doc.add_heading("Executive Summary", level=1)
    exec_summary = generate_executive_summary(results)
    for bullet in exec_summary:
        # Strip markdown bold markers for docx
        clean = bullet.replace("**", "")
        p = doc.add_paragraph(clean, style="List Bullet")

    # Install counts chart
    if "install_counts" in plots:
        doc.add_heading("Installation Counts", level=1)
        doc.add_picture(plots["install_counts"], width=Inches(6))

    # Market share
    installs = results.get("competitor_installs", {})
    share = results.get("competitor_market_share", {})
    if installs:
        doc.add_heading("Market Share", level=1)
        if "market_share" in plots:
            doc.add_picture(plots["market_share"], width=Inches(5))

        table = doc.add_table(rows=1, cols=3)
        table.style = "Light Grid Accent 1"
        hdr = table.rows[0].cells
        hdr[0].text = "Competitor"
        hdr[1].text = "Installs"
        hdr[2].text = "Share"
        for comp, count in installs.items():
            row = table.add_row().cells
            row[0].text = comp
            row[1].text = f"{count:,.0f}"
            row[2].text = f"{share.get(comp, 0)}%"

    # Top apps
    top_apps = results.get("top_competitor_apps", [])
    if top_apps:
        doc.add_heading("Top Competitor Products", level=1)
        table = doc.add_table(rows=1, cols=4)
        table.style = "Light Grid Accent 1"
        hdr = table.rows[0].cells
        hdr[0].text = "Rank"
        hdr[1].text = "App"
        hdr[2].text = "Competitor"
        hdr[3].text = "Installs"
        for i, app in enumerate(top_apps[:15]):
            row = table.add_row().cells
            row[0].text = str(i + 1)
            row[1].text = str(app.get("app", "?"))
            row[2].text = str(app.get("competitor", "?"))
            row[3].text = f"{app.get('installs', app.get('count', 0)):,.0f}"

    # Trends
    if "install_trends" in plots:
        doc.add_heading("Trends", level=1)
        doc.add_picture(plots["install_trends"], width=Inches(6))

    # Categories
    if "category_breakdown" in plots:
        doc.add_heading("Security Categories", level=1)
        doc.add_picture(plots["category_breakdown"], width=Inches(6))

    # Microsoft vs Competitors
    if "ms_vs_competitors" in plots:
        doc.add_heading("Microsoft vs Competitors", level=1)
        doc.add_picture(plots["ms_vs_competitors"], width=Inches(6))

    # Footer
    doc.add_paragraph("")
    footer = doc.add_paragraph("Auto-generated by scope-compete-insights skill.")
    footer.style = "Subtitle"

    doc.save(output_path)
    print(f"[Report] DOCX saved: {output_path}")


def main():
    args = parse_args()

    if not os.path.exists(args.input):
        print(f"Error: Input file not found: {args.input}")
        return 1

    # Load analysis results
    with open(args.input, "r", encoding="utf-8") as f:
        results = json.load(f)

    print(f"[Report] Loaded analysis results from {args.input}")

    # Setup output directories
    os.makedirs(args.output, exist_ok=True)
    plots_dir = args.plots_dir or os.path.join(args.output, "plots")

    # Generate plots
    plots = generate_plots(results, plots_dir)

    # Parse output formats
    formats = [fmt.strip().lower() for fmt in args.format.split(",")]

    # Generate Markdown report
    if "md" in formats:
        md_path = os.path.join(args.output, "compete_report.md")
        render_markdown(results, plots, args.template, md_path, args.title)

    # Generate DOCX report
    if "docx" in formats:
        docx_path = os.path.join(args.output, "compete_report.docx")
        generate_docx(results, plots, docx_path, args.title)

    print(f"\n[Report] Done! Reports saved to: {args.output}/")
    return 0


if __name__ == "__main__":
    sys.exit(main())
