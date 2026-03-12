#!/usr/bin/env python3
"""
download_ss.py — Download SCOPE structured stream (.ss) data via Playwright + Edge.

Tiered acquisition strategy:
  1. Try direct HTTP fetch (no auth)
  2. Launch Microsoft Edge via Playwright with cached cookies
  3. If no valid cache, open headed browser for interactive Microsoft SSO
  4. Save session cookies for future runs (8-hour TTL)

Usage:
  python download_ss.py --url "https://cosmos.example.com/streams/result.ss" --output data/compete_data.csv
  python download_ss.py --url "https://portal.example.com/streams" --output data/output.csv --cookies .cache/cookies.json
  python download_ss.py --help
"""

import argparse
import csv
import json
import os
import shutil
import subprocess
import sys
import time
import urllib.request
import urllib.error


COOKIE_MAX_AGE_HOURS = 8
DEFAULT_COOKIES_PATH = os.path.join(".scope-compete-insights-cache", "cookies.json")
DEFAULT_TIMEOUT_MS = 120000  # 2 minutes for SSO


def parse_args():
    parser = argparse.ArgumentParser(
        description="Download SCOPE .ss structured stream data with Edge authentication.",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Examples:
  # Download with default settings
  python download_ss.py --url "https://cosmos.example.com/stream.ss" --output data/output.csv

  # Use custom cookie cache location
  python download_ss.py --url "https://portal.example.com" --output data/output.csv --cookies my_cookies.json

  # Specify output format
  python download_ss.py --url "https://portal.example.com" --output data/output.tsv --format tsv

  # Force re-authentication (ignore cached cookies)
  python download_ss.py --url "https://portal.example.com" --output data/output.csv --force-auth

  # Skip browser, try scope.exe export instead
  python download_ss.py --scope-export "cosmo://myvc/streams/result.ss" --output data/output.csv
        """,
    )
    parser.add_argument("--url", type=str, help="URL of the .ss file or landing page with streams")
    parser.add_argument("--output", type=str, required=True, help="Local path to save the downloaded data")
    parser.add_argument("--cookies", type=str, default=DEFAULT_COOKIES_PATH, help=f"Path to cookie cache file (default: {DEFAULT_COOKIES_PATH})")
    parser.add_argument("--format", type=str, choices=["csv", "tsv", "ss", "auto"], default="auto", help="Expected data format (default: auto-detect)")
    parser.add_argument("--force-auth", action="store_true", help="Force re-authentication, ignoring cached cookies")
    parser.add_argument("--timeout", type=int, default=DEFAULT_TIMEOUT_MS, help=f"SSO timeout in ms (default: {DEFAULT_TIMEOUT_MS})")
    parser.add_argument("--scope-export", type=str, help="Use scope.exe to export this stream path instead of browser download")
    return parser.parse_args()


def try_direct_fetch(url, output_path):
    """Tier 0: Try a direct HTTP GET without authentication."""
    print(f"[Tier 0] Attempting direct HTTP fetch: {url}")
    try:
        req = urllib.request.Request(url, headers={"User-Agent": "scope-compete-insights/1.0"})
        with urllib.request.urlopen(req, timeout=30) as response:
            if response.status == 200:
                content = response.read()
                os.makedirs(os.path.dirname(output_path) or ".", exist_ok=True)
                with open(output_path, "wb") as f:
                    f.write(content)
                print(f"[Tier 0] Success — saved {len(content)} bytes to {output_path}")
                return True
    except (urllib.error.HTTPError, urllib.error.URLError, OSError) as e:
        print(f"[Tier 0] Direct fetch failed: {e}")
    return False


def try_scope_export(stream_path, output_path):
    """Tier 3: Use scope.exe to export a structured stream to CSV."""
    scope_exe = shutil.which("scope.exe") or shutil.which("scope")
    if not scope_exe:
        print("[Tier 3] scope.exe not found on PATH — skipping")
        return False

    print(f"[Tier 3] Exporting via scope.exe: {stream_path}")
    os.makedirs(os.path.dirname(output_path) or ".", exist_ok=True)
    try:
        result = subprocess.run(
            [scope_exe, "export", stream_path, output_path],
            capture_output=True, text=True, timeout=300
        )
        if result.returncode == 0 and os.path.exists(output_path):
            size = os.path.getsize(output_path)
            print(f"[Tier 3] Success — exported {size} bytes to {output_path}")
            return True
        else:
            print(f"[Tier 3] scope.exe failed (rc={result.returncode}): {result.stderr[:500]}")
    except subprocess.TimeoutExpired:
        print("[Tier 3] scope.exe timed out after 300s")
    except FileNotFoundError:
        print("[Tier 3] scope.exe not found")
    return False


def cookies_are_valid(cookies_path, max_age_hours=COOKIE_MAX_AGE_HOURS):
    """Check if cached cookies exist and are younger than max_age_hours."""
    if not os.path.exists(cookies_path):
        return False
    age_hours = (time.time() - os.path.getmtime(cookies_path)) / 3600
    if age_hours >= max_age_hours:
        print(f"[Auth] Cookie cache is {age_hours:.1f}h old (max {max_age_hours}h) — expired")
        return False
    print(f"[Auth] Cookie cache is {age_hours:.1f}h old — valid")
    return True


def download_with_playwright(url, output_path, cookies_path, force_auth=False, timeout_ms=DEFAULT_TIMEOUT_MS):
    """Tier 2: Launch Edge via Playwright, authenticate if needed, download data."""
    try:
        from playwright.sync_api import sync_playwright
    except ImportError:
        print("[Tier 2] Playwright not installed. Install with:")
        print("  pip install playwright && playwright install msedge")
        return False

    os.makedirs(os.path.dirname(output_path) or ".", exist_ok=True)
    os.makedirs(os.path.dirname(cookies_path) or ".", exist_ok=True)

    print(f"[Tier 2] Launching Microsoft Edge via Playwright...")

    with sync_playwright() as p:
        # Launch Edge (not Chromium)
        browser = p.chromium.launch(
            channel="msedge",
            headless=False  # Headed mode required for interactive SSO
        )

        # Create context — with or without cached cookies
        use_cache = not force_auth and cookies_are_valid(cookies_path)
        if use_cache:
            print(f"[Tier 2] Restoring session from {cookies_path}")
            context = browser.new_context(storage_state=cookies_path)
        else:
            print("[Tier 2] Starting fresh session (no valid cookie cache)")
            context = browser.new_context()

        page = context.new_page()
        page.set_default_timeout(timeout_ms)

        # Navigate to the target URL
        print(f"[Tier 2] Navigating to: {url}")
        page.goto(url, wait_until="domcontentloaded")

        # Check if we hit a login page
        current_url = page.url
        if "login.microsoftonline.com" in current_url or "login.live.com" in current_url:
            print("[Tier 2] Microsoft SSO detected — please complete authentication in the Edge window.")
            print("[Tier 2] Waiting up to 2 minutes for login to complete...")

            # Wait for redirect back to the target domain
            try:
                page.wait_for_url(
                    lambda u: "login.microsoftonline.com" not in u and "login.live.com" not in u,
                    timeout=timeout_ms
                )
                print("[Tier 2] Authentication successful!")
            except Exception as e:
                print(f"[Tier 2] Authentication timed out or failed: {e}")
                browser.close()
                return False

        # Save cookies for future runs
        print(f"[Tier 2] Saving session cookies to {cookies_path}")
        context.storage_state(path=cookies_path)

        # Attempt to download the data
        downloaded = False

        # Strategy 1: Direct page content (if the URL returns data directly)
        content_type = ""
        try:
            response = page.request.get(url)
            content_type = response.headers.get("content-type", "")
        except Exception:
            pass

        if "text/csv" in content_type or "text/tab-separated" in content_type or "application/octet-stream" in content_type:
            print("[Tier 2] Direct download detected — saving response body")
            try:
                resp = page.request.get(url)
                with open(output_path, "wb") as f:
                    f.write(resp.body())
                downloaded = True
            except Exception as e:
                print(f"[Tier 2] Direct download failed: {e}")

        # Strategy 2: Look for download links on the page
        if not downloaded:
            print("[Tier 2] Looking for download links on the page...")
            download_selectors = [
                "a[href*='.csv']",
                "a[href*='.tsv']",
                "a[href*='.ss']",
                "a[href*='download']",
                "a[href*='export']",
                "button:has-text('Download')",
                "button:has-text('Export')",
                "a:has-text('Download')",
                "a:has-text('Export')",
            ]
            for selector in download_selectors:
                try:
                    element = page.query_selector(selector)
                    if element:
                        print(f"[Tier 2] Found download element: {selector}")
                        with page.expect_download(timeout=60000) as download_info:
                            element.click()
                        download = download_info.value
                        download.save_as(output_path)
                        print(f"[Tier 2] Downloaded: {download.suggested_filename} -> {output_path}")
                        downloaded = True
                        break
                except Exception:
                    continue

        # Strategy 3: Scrape table data from the page
        if not downloaded:
            print("[Tier 2] No download link found — attempting to scrape table data from page...")
            try:
                tables = page.query_selector_all("table")
                if tables:
                    # Get the largest table
                    best_table = None
                    best_rows = 0
                    for table in tables:
                        rows = table.query_selector_all("tr")
                        if len(rows) > best_rows:
                            best_rows = len(rows)
                            best_table = table

                    if best_table and best_rows > 1:
                        rows = best_table.query_selector_all("tr")
                        with open(output_path, "w", newline="", encoding="utf-8") as f:
                            writer = csv.writer(f)
                            for row in rows:
                                cells = row.query_selector_all("th, td")
                                writer.writerow([cell.inner_text().strip() for cell in cells])
                        print(f"[Tier 2] Scraped table with {best_rows} rows -> {output_path}")
                        downloaded = True
            except Exception as e:
                print(f"[Tier 2] Table scraping failed: {e}")

        browser.close()

        if downloaded:
            size = os.path.getsize(output_path)
            print(f"[Tier 2] Success — saved {size} bytes to {output_path}")
            return True
        else:
            print("[Tier 2] Could not download data. The page may require manual interaction.")
            print("[Tier 2] Try opening the URL in Edge manually and downloading the file.")
            return False


def convert_ss_to_csv(ss_path, csv_path):
    """Attempt to convert a .ss file to CSV using scope.exe or heuristic parsing."""
    # Try scope.exe view first
    scope_exe = shutil.which("scope.exe") or shutil.which("scope")
    if scope_exe:
        print(f"[Convert] Trying scope.exe view on {ss_path}...")
        try:
            result = subprocess.run(
                [scope_exe, "view", ss_path],
                capture_output=True, text=True, timeout=60
            )
            if result.returncode == 0 and result.stdout.strip():
                with open(csv_path, "w", encoding="utf-8") as f:
                    f.write(result.stdout)
                print(f"[Convert] Converted via scope.exe view -> {csv_path}")
                return True
        except Exception as e:
            print(f"[Convert] scope.exe view failed: {e}")

    # Heuristic: check if the .ss file is actually TSV/CSV text
    print(f"[Convert] Attempting heuristic text parse of {ss_path}...")
    try:
        with open(ss_path, "r", encoding="utf-8", errors="replace") as f:
            first_lines = [f.readline() for _ in range(5)]
        # Check if it looks like delimited text
        for line in first_lines:
            if "\t" in line or "," in line:
                print("[Convert] File appears to be delimited text — copying as-is")
                shutil.copy2(ss_path, csv_path)
                return True
    except Exception:
        pass

    print(f"[Convert] Cannot convert .ss binary format without Scope SDK.")
    print(f"[Convert] Try: scope.exe export <stream_path> {csv_path}")
    return False


def main():
    args = parse_args()

    # If scope-export path provided, use scope.exe directly
    if args.scope_export:
        if try_scope_export(args.scope_export, args.output):
            return 0
        print("scope.exe export failed. Provide --url to try browser download.")
        return 1

    if not args.url:
        print("Error: --url is required (or use --scope-export for scope.exe)")
        return 1

    # Tier 0: Try direct HTTP fetch
    if try_direct_fetch(args.url, args.output):
        # Check if we got a .ss file that needs conversion
        if args.output.endswith(".csv") and not _looks_like_csv(args.output):
            ss_temp = args.output + ".ss"
            os.rename(args.output, ss_temp)
            if convert_ss_to_csv(ss_temp, args.output):
                os.remove(ss_temp)
            else:
                os.rename(ss_temp, args.output)
                print("Downloaded file may be .ss binary — conversion needed")
        return 0

    # Tier 2: Playwright + Edge
    if download_with_playwright(args.url, args.output, args.cookies, args.force_auth, args.timeout):
        # Check if conversion needed
        if args.output.endswith(".ss") or (os.path.exists(args.output) and not _looks_like_csv(args.output)):
            csv_path = args.output.rsplit(".", 1)[0] + ".csv"
            if convert_ss_to_csv(args.output, csv_path):
                print(f"Converted to CSV: {csv_path}")
        return 0

    # Tier 3: scope.exe as last resort
    print("\n[Fallback] Trying scope.exe export...")
    if try_scope_export(args.url, args.output):
        return 0

    print("\nAll download methods failed. Options:")
    print("  1. Download the file manually in Edge and re-run with a local file path")
    print("  2. Check the URL and your network/VPN connection")
    print("  3. Ensure scope.exe is installed and on PATH")
    return 1


def _looks_like_csv(filepath):
    """Quick check if a file looks like CSV/TSV text."""
    try:
        with open(filepath, "r", encoding="utf-8", errors="strict") as f:
            line = f.readline()
            return "\t" in line or "," in line
    except (UnicodeDecodeError, OSError):
        return False


if __name__ == "__main__":
    sys.exit(main())
