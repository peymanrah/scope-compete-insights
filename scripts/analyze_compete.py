#!/usr/bin/env python3
"""
analyze_compete.py — Run competitive security posture analysis on tabular data.

Reads a CSV/TSV file, identifies relevant columns, and runs a set of competitive
analysis queries (install counts, market share, trends, categories, segments).

Usage:
  python analyze_compete.py --input data/compete_data.csv --competitors "CrowdStrike,Google Security,Palo Alto" --output-dir data/analysis
  python analyze_compete.py --input data/compete_data.csv --output-dir data/analysis --column-map '{"app": "AppName", "installs": "InstallCount"}'
  python analyze_compete.py --help
"""

import argparse
import csv
import json
import os
import re
import sys
from collections import defaultdict
from datetime import datetime

# Try pandas; fall back to csv stdlib if unavailable
try:
    import pandas as pd
    HAS_PANDAS = True
except ImportError:
    HAS_PANDAS = False

DEFAULT_COMPETITORS = [
    "CrowdStrike", "Google Security", "Mandiant", "Palo Alto",
    "SentinelOne", "Sophos", "Symantec", "Broadcom",
    "Carbon Black", "Trend Micro", "McAfee", "Trellix",
    "Fortinet", "Check Point", "Zscaler", "Okta",
]

CATEGORY_PATTERNS = {
    "Endpoint": ["edr", "endpoint", "falcon", "cortex", "sentinel", "defender", "carbon black", "anti-virus", "antivirus", "malware"],
    "Network": ["firewall", "network", "ngfw", "prisma", "fortigate", "checkpoint"],
    "Identity": ["identity", "iam", "sso", "okta", "entra", "azure ad", "conditional access"],
    "Cloud": ["cloud", "cspm", "cwpp", "workload", "container", "kubernetes"],
    "Email": ["email", "phishing", "proofpoint", "mimecast", "spam"],
    "SIEM/SOAR": ["siem", "soar", "sentinel", "chronicle", "splunk", "qradar", "xsoar"],
    "Other": [],
}


def parse_args():
    parser = argparse.ArgumentParser(
        description="Run competitive security posture analysis on tabular data.",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Examples:
  # Basic analysis with default competitors
  python analyze_compete.py --input data/compete_data.csv --output-dir data/analysis

  # Custom competitor list
  python analyze_compete.py --input data/compete_data.csv \\
    --competitors "CrowdStrike,Palo Alto,SentinelOne" --output-dir data/analysis

  # Explicit column mapping (if auto-detect fails)
  python analyze_compete.py --input data/compete_data.csv --output-dir data/analysis \\
    --column-map '{"app": "ProductName", "installs": "UserCount", "date": "ReportDate", "segment": "OrgSize"}'

  # List columns only (for debugging)
  python analyze_compete.py --input data/compete_data.csv --list-columns
        """,
    )
    parser.add_argument("--input", type=str, required=True, help="Path to CSV/TSV data file")
    parser.add_argument("--competitors", type=str, default=",".join(DEFAULT_COMPETITORS), help="Comma-separated competitor names")
    parser.add_argument("--output-dir", type=str, default="data/analysis", help="Directory for output files")
    parser.add_argument("--column-map", type=str, help='JSON mapping: {"app": "ColName", "installs": "ColName", "date": "ColName", "segment": "ColName"}')
    parser.add_argument("--list-columns", action="store_true", help="List discovered columns and exit")
    parser.add_argument("--queries", type=str, help="Path to custom queries JSON file")
    parser.add_argument("--top-n", type=int, default=20, help="Number of top items to include (default: 20)")
    return parser.parse_args()


def detect_delimiter(filepath):
    """Auto-detect CSV vs TSV delimiter."""
    with open(filepath, "r", encoding="utf-8", errors="replace") as f:
        sample = f.read(4096)
    tabs = sample.count("\t")
    commas = sample.count(",")
    return "\t" if tabs > commas else ","


def load_data(filepath):
    """Load data file into a pandas DataFrame or list of dicts."""
    delimiter = detect_delimiter(filepath)
    delim_name = "TSV" if delimiter == "\t" else "CSV"
    print(f"[Load] Detected {delim_name} format for {filepath}")

    if HAS_PANDAS:
        df = pd.read_csv(filepath, sep=delimiter, encoding="utf-8", on_bad_lines="skip", low_memory=False)
        print(f"[Load] Loaded {len(df)} rows, {len(df.columns)} columns")
        return df
    else:
        rows = []
        with open(filepath, "r", encoding="utf-8", errors="replace") as f:
            reader = csv.DictReader(f, delimiter=delimiter)
            for row in reader:
                rows.append(row)
        print(f"[Load] Loaded {len(rows)} rows (pandas not available, using csv module)")
        return rows


def discover_columns(df):
    """Scan column names to identify semantic fields."""
    if HAS_PANDAS:
        columns = list(df.columns)
    else:
        columns = list(df[0].keys()) if df else []

    mapping = {"app": None, "installs": None, "date": None, "segment": None}

    app_patterns = re.compile(r"(app|product|software|package|program|name)", re.I)
    install_patterns = re.compile(r"(install|count|user|device|machine|total|num|quantity)", re.I)
    date_patterns = re.compile(r"(date|time|timestamp|period|week|month|day|created)", re.I)
    segment_patterns = re.compile(r"(segment|category|type|group|org|size|tier|region|geo)", re.I)

    for col in columns:
        col_lower = col.lower()
        if mapping["app"] is None and app_patterns.search(col_lower):
            mapping["app"] = col
        if mapping["installs"] is None and install_patterns.search(col_lower):
            # Prefer columns with numeric-sounding names
            if not app_patterns.search(col_lower):  # Avoid "AppName" matching both
                mapping["installs"] = col
        if mapping["date"] is None and date_patterns.search(col_lower):
            mapping["date"] = col
        if mapping["segment"] is None and segment_patterns.search(col_lower):
            mapping["segment"] = col

    return columns, mapping


def match_competitor(app_name, competitors):
    """Match an app name to a competitor. Returns competitor name or None."""
    if not isinstance(app_name, str):
        return None
    app_lower = app_name.lower()
    for comp in competitors:
        if comp.lower() in app_lower:
            return comp
    return None


def infer_category(app_name):
    """Infer security category from app name."""
    if not isinstance(app_name, str):
        return "Other"
    app_lower = app_name.lower()
    for category, patterns in CATEGORY_PATTERNS.items():
        if category == "Other":
            continue
        for pattern in patterns:
            if pattern in app_lower:
                return category
    return "Other"


def run_analysis_pandas(df, competitors, column_map, top_n):
    """Run all analysis queries using pandas."""
    app_col = column_map["app"]
    install_col = column_map["installs"]
    date_col = column_map.get("date")
    segment_col = column_map.get("segment")

    results = {}

    # Tag rows with competitor matches
    df["_competitor"] = df[app_col].apply(lambda x: match_competitor(x, competitors))
    df["_category"] = df[app_col].apply(infer_category)
    compete_df = df[df["_competitor"].notna()].copy()

    total_compete_rows = len(compete_df)
    print(f"[Analysis] Found {total_compete_rows} rows matching competitors out of {len(df)} total")

    if total_compete_rows == 0:
        print("[Analysis] WARNING: No competitor matches found. Check column mapping and competitor names.")
        results["warning"] = "No competitor matches found in data"
        results["all_columns"] = list(df.columns)
        results["sample_app_values"] = df[app_col].head(20).tolist() if app_col else []
        return results

    # Ensure install column is numeric
    if install_col and install_col in df.columns:
        compete_df[install_col] = pd.to_numeric(compete_df[install_col], errors="coerce").fillna(1)
        has_installs = True
    else:
        has_installs = False

    # Query 1: Competitor app install counts
    if has_installs:
        q1 = compete_df.groupby("_competitor")[install_col].sum().sort_values(ascending=False)
        results["competitor_installs"] = q1.to_dict()
    else:
        q1 = compete_df["_competitor"].value_counts()
        results["competitor_installs"] = q1.to_dict()

    # Query 2: Market share
    total = sum(results["competitor_installs"].values())
    results["competitor_market_share"] = {k: round(v / total * 100, 2) if total > 0 else 0 for k, v in results["competitor_installs"].items()}

    # Query 3: Install trends (if date column exists)
    if date_col and date_col in compete_df.columns:
        try:
            compete_df["_date_parsed"] = pd.to_datetime(compete_df[date_col], errors="coerce")
            compete_df["_period"] = compete_df["_date_parsed"].dt.to_period("W")
            if has_installs:
                trends = compete_df.groupby(["_period", "_competitor"])[install_col].sum().reset_index()
            else:
                trends = compete_df.groupby(["_period", "_competitor"]).size().reset_index(name="count")
            trends["_period"] = trends["_period"].astype(str)
            results["install_trends"] = trends.to_dict(orient="records")
        except Exception as e:
            results["install_trends"] = f"Could not compute trends: {e}"
    else:
        results["install_trends"] = "No date column available"

    # Query 4: Top competitor apps
    if has_installs:
        q4 = compete_df.groupby(app_col).agg({install_col: "sum", "_competitor": "first"}).sort_values(install_col, ascending=False).head(top_n)
        results["top_competitor_apps"] = [
            {"app": idx, "competitor": row["_competitor"], "installs": row[install_col]}
            for idx, row in q4.iterrows()
        ]
    else:
        q4 = compete_df[app_col].value_counts().head(top_n)
        results["top_competitor_apps"] = [{"app": app, "count": count} for app, count in q4.items()]

    # Query 5: Category breakdown
    if has_installs:
        q5 = compete_df.groupby("_category").agg(
            unique_apps=(app_col, "nunique"),
            total_installs=(install_col, "sum")
        ).sort_values("total_installs", ascending=False)
        results["category_breakdown"] = q5.reset_index().to_dict(orient="records")
    else:
        q5 = compete_df["_category"].value_counts()
        results["category_breakdown"] = [{"category": cat, "count": cnt} for cat, cnt in q5.items()]

    # Query 6: User segment breakdown (if segment column exists)
    if segment_col and segment_col in compete_df.columns:
        if has_installs:
            q6 = compete_df.pivot_table(index="_competitor", columns=segment_col, values=install_col, aggfunc="sum", fill_value=0)
        else:
            q6 = compete_df.pivot_table(index="_competitor", columns=segment_col, aggfunc="size", fill_value=0)
        results["segment_breakdown"] = q6.to_dict()
    else:
        results["segment_breakdown"] = "No segment column available"

    # Query 7: Microsoft vs competitors
    ms_patterns = ["microsoft", "defender", "sentinel", "entra", "azure"]
    df["_is_microsoft"] = df[app_col].apply(
        lambda x: any(p in str(x).lower() for p in ms_patterns) if isinstance(x, str) else False
    )
    if has_installs:
        ms_installs = df[df["_is_microsoft"]][install_col].sum()
    else:
        ms_installs = df["_is_microsoft"].sum()
    results["ms_vs_competitors"] = {"Microsoft": float(ms_installs)}
    results["ms_vs_competitors"].update(results["competitor_installs"])

    # Metadata
    results["metadata"] = {
        "total_rows": len(df),
        "compete_rows": total_compete_rows,
        "competitors_found": list(compete_df["_competitor"].unique()),
        "columns_used": {k: v for k, v in column_map.items() if v is not None},
        "analysis_date": datetime.now().isoformat(),
    }

    return results


def run_analysis_stdlib(data, competitors, column_map, top_n):
    """Run analysis using only stdlib (no pandas). Simplified version."""
    app_col = column_map["app"]
    install_col = column_map["installs"]

    results = {}
    competitor_counts = defaultdict(float)
    app_counts = defaultdict(lambda: {"count": 0, "competitor": None})
    category_counts = defaultdict(float)
    total_compete = 0

    for row in data:
        app_name = row.get(app_col, "")
        comp = match_competitor(app_name, competitors)
        if comp:
            total_compete += 1
            installs = 1
            if install_col and install_col in row:
                try:
                    installs = float(row[install_col])
                except (ValueError, TypeError):
                    installs = 1
            competitor_counts[comp] += installs
            app_counts[app_name]["count"] += installs
            app_counts[app_name]["competitor"] = comp
            category_counts[infer_category(app_name)] += installs

    print(f"[Analysis] Found {total_compete} rows matching competitors out of {len(data)} total")

    if total_compete == 0:
        results["warning"] = "No competitor matches found"
        return results

    results["competitor_installs"] = dict(sorted(competitor_counts.items(), key=lambda x: -x[1]))
    total = sum(competitor_counts.values())
    results["competitor_market_share"] = {k: round(v / total * 100, 2) for k, v in results["competitor_installs"].items()}
    results["top_competitor_apps"] = sorted(
        [{"app": k, "competitor": v["competitor"], "installs": v["count"]} for k, v in app_counts.items()],
        key=lambda x: -x["installs"]
    )[:top_n]
    results["category_breakdown"] = [{"category": k, "total_installs": v} for k, v in sorted(category_counts.items(), key=lambda x: -x[1])]
    results["install_trends"] = "Requires pandas for time-series analysis"
    results["segment_breakdown"] = "Requires pandas for pivot table analysis"
    results["metadata"] = {
        "total_rows": len(data),
        "compete_rows": total_compete,
        "analysis_date": datetime.now().isoformat(),
    }
    return results


def save_results(results, output_dir):
    """Save analysis results as JSON and per-query CSVs."""
    os.makedirs(output_dir, exist_ok=True)

    # Save summary JSON
    summary_path = os.path.join(output_dir, "analysis_summary.json")
    with open(summary_path, "w", encoding="utf-8") as f:
        json.dump(results, f, indent=2, default=str)
    print(f"[Output] Saved summary: {summary_path}")

    # Save per-query CSVs
    for key in ["competitor_installs", "competitor_market_share"]:
        if key in results and isinstance(results[key], dict):
            path = os.path.join(output_dir, f"{key}.csv")
            with open(path, "w", newline="", encoding="utf-8") as f:
                writer = csv.writer(f)
                writer.writerow(["Name", "Value"])
                for k, v in results[key].items():
                    writer.writerow([k, v])
            print(f"[Output] Saved: {path}")

    if "top_competitor_apps" in results and isinstance(results["top_competitor_apps"], list):
        path = os.path.join(output_dir, "top_competitor_apps.csv")
        with open(path, "w", newline="", encoding="utf-8") as f:
            if results["top_competitor_apps"]:
                writer = csv.DictWriter(f, fieldnames=results["top_competitor_apps"][0].keys())
                writer.writeheader()
                writer.writerows(results["top_competitor_apps"])
        print(f"[Output] Saved: {path}")

    if "category_breakdown" in results and isinstance(results["category_breakdown"], list):
        path = os.path.join(output_dir, "category_breakdown.csv")
        with open(path, "w", newline="", encoding="utf-8") as f:
            if results["category_breakdown"]:
                writer = csv.DictWriter(f, fieldnames=results["category_breakdown"][0].keys())
                writer.writeheader()
                writer.writerows(results["category_breakdown"])
        print(f"[Output] Saved: {path}")

    return summary_path


def main():
    args = parse_args()

    if not os.path.exists(args.input):
        print(f"Error: Input file not found: {args.input}")
        return 1

    # Load data
    data = load_data(args.input)

    # Discover or apply column mapping
    if HAS_PANDAS:
        all_columns, auto_mapping = discover_columns(data)
    else:
        all_columns, auto_mapping = discover_columns(data)

    if args.list_columns:
        print("\n=== Discovered Columns ===")
        for i, col in enumerate(all_columns):
            print(f"  {i+1}. {col}")
        print(f"\n=== Auto-detected Mapping ===")
        for role, col in auto_mapping.items():
            print(f"  {role}: {col or '(not found)'}")
        return 0

    # Apply explicit column map if provided
    column_map = auto_mapping.copy()
    if args.column_map:
        try:
            explicit = json.loads(args.column_map)
            column_map.update(explicit)
        except json.JSONDecodeError as e:
            print(f"Error: Invalid --column-map JSON: {e}")
            return 1

    print(f"\n=== Column Mapping ===")
    for role, col in column_map.items():
        print(f"  {role}: {col or '(not found)'}")

    if not column_map["app"]:
        print(f"\nError: Could not identify an app/product name column.")
        print(f"Available columns: {all_columns}")
        print(f"Use --column-map to specify: --column-map '{{\"app\": \"YourColumnName\"}}'")
        return 1

    # Parse competitors
    competitors = [c.strip() for c in args.competitors.split(",") if c.strip()]
    print(f"\n=== Competitors ({len(competitors)}) ===")
    for comp in competitors:
        print(f"  - {comp}")

    # Run analysis
    print(f"\n=== Running Analysis ===")
    if HAS_PANDAS:
        results = run_analysis_pandas(data, competitors, column_map, args.top_n)
    else:
        results = run_analysis_stdlib(data, competitors, column_map, args.top_n)

    # Save results
    summary_path = save_results(results, args.output_dir)

    # Print summary
    print(f"\n=== Analysis Complete ===")
    if "competitor_installs" in results:
        print("Competitor Install Counts:")
        for comp, count in results["competitor_installs"].items():
            share = results.get("competitor_market_share", {}).get(comp, "?")
            print(f"  {comp}: {count:,.0f} ({share}%)")

    print(f"\nFull results saved to: {args.output_dir}/")
    return 0


if __name__ == "__main__":
    sys.exit(main())
