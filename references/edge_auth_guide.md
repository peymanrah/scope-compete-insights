# Microsoft Edge Authentication with Playwright

Guide for using Playwright with Microsoft Edge to authenticate against Microsoft services (Cosmos, ADLA, Azure portals) and download SCOPE output data.

---

## Setup

### Install Playwright and Edge channel

```bash
pip install playwright
playwright install msedge
```

This installs the Playwright Python package and downloads the Microsoft Edge browser channel. Edge is required (not Chrome/Chromium) for compatibility with Microsoft corporate SSO policies that may restrict non-Edge browsers.

### Verify Edge installation

```bash
playwright install --dry-run msedge
```

If Edge is already installed system-wide, Playwright can use it. If not, the `playwright install msedge` command downloads a compatible version.

---

## Launching Edge (not Chromium)

The key difference from standard Playwright usage:

```python
from playwright.sync_api import sync_playwright

with sync_playwright() as p:
    # IMPORTANT: Use channel="msedge" to launch Edge, not default Chromium
    browser = p.chromium.launch(
        channel="msedge",
        headless=False  # Must be headed for interactive SSO
    )
    context = browser.new_context()
    page = context.new_page()
```

**Why `chromium.launch` with `channel="msedge"`?** Playwright's Edge support is built on the Chromium engine. The `channel` parameter tells Playwright to use the Edge binary instead of its bundled Chromium. This is NOT the same as using Chromium — Edge-specific features (profile sync, enterprise policies, Microsoft SSO integration) are available.

**Why `headless=False`?** Microsoft SSO with MFA requires user interaction (entering credentials, approving MFA prompt). Headless mode cannot handle this. After initial authentication, cookies are cached so subsequent runs may not need interaction.

---

## Microsoft SSO Authentication Flow

### What to expect

When navigating to a Microsoft-authenticated URL, the typical flow is:

1. **Redirect to login.microsoftonline.com** — The service redirects to Microsoft's identity provider
2. **Email/username prompt** — User enters their work email
3. **Password prompt** — User enters password (may be on a separate page)
4. **MFA challenge** — Authenticator app push, SMS code, or security key
5. **Redirect back** — After successful auth, redirected back to the original URL
6. **Consent prompt** (sometimes) — First-time access may require app consent

### Detecting authentication completion

```python
# Wait for redirect back to the target domain after SSO
page.goto(target_url)

# Wait for the URL to return to the target domain (not login.microsoftonline.com)
page.wait_for_url(f"**/{target_domain}/**", timeout=120000)  # 2 min for user to complete SSO
```

Alternatively, wait for a specific element that only appears after auth:

```python
page.wait_for_selector("text=My Streams", timeout=120000)
```

---

## Cookie Caching

### Save session state after authentication

```python
# After successful authentication, save all cookies and localStorage
context.storage_state(path="cookies.json")
```

This saves a JSON file containing:
- All cookies (including Microsoft auth cookies)
- localStorage data
- Session tokens embedded in cookies

### Restore session state on next run

```python
# Check if cached cookies exist and are recent (< 8 hours)
import os, time

cookies_path = "cookies.json"
max_age_hours = 8

if os.path.exists(cookies_path):
    age_hours = (time.time() - os.path.getmtime(cookies_path)) / 3600
    if age_hours < max_age_hours:
        # Reuse cached session
        context = browser.new_context(storage_state=cookies_path)
        page = context.new_page()
        page.goto(target_url)
        # Check if we're actually authenticated (not redirected to login)
        if "login.microsoftonline.com" not in page.url:
            print("Authenticated via cached cookies")
        else:
            print("Cached cookies expired, re-authenticating...")
            # Fall through to fresh auth
```

### Cookie expiration

Microsoft auth cookies typically last:
- **Session cookies:** Until browser closes (but Playwright contexts persist them via storage_state)
- **Persistent cookies:** 1-24 hours depending on the service and tenant policies
- **Refresh tokens:** Up to 90 days (but we don't extract these directly)

The 8-hour TTL on our cache file is a practical balance — long enough to avoid re-auth during a work session, short enough to respect token expiration.

---

## Downloading Files

### Listening for downloads

```python
# Set up download handling before triggering the download
with page.expect_download() as download_info:
    # Click the download button or link
    page.click("text=Download")  # or whatever triggers the download

download = download_info.value
download.save_as("output/compete_data.csv")
print(f"Downloaded: {download.suggested_filename}")
```

### Direct URL downloads (if the .ss file has a direct URL)

```python
# If you have a direct download URL, use the page to navigate
# (this preserves auth cookies)
response = page.goto(direct_download_url)
if response.headers.get("content-type", "").startswith("application/octet-stream"):
    # It's a file download, save it
    with open("output/data.ss", "wb") as f:
        f.write(response.body())
```

---

## Troubleshooting

### "Access Denied" after cookie restore
- Cookies may have expired. Delete the cache file and re-authenticate.
- The tenant may have conditional access policies requiring fresh auth.

### Edge not found
- Run `playwright install msedge` to install the Edge channel.
- On Windows, Playwright can also use the system-installed Edge at `C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe`.

### MFA loop (keeps asking for MFA)
- Some tenants require MFA for every session regardless of cookies.
- Consider using a longer-lived token approach if available (e.g., device code flow via MSAL).

### SSL/Certificate errors
- Corporate networks may use proxy certificates. Add: `browser = p.chromium.launch(channel="msedge", headless=False, ignore_default_args=["--disable-extensions"])`

### Slow page loads
- Cosmos portals can be heavy. Increase timeouts: `page.set_default_timeout(60000)`
