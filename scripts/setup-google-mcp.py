#!/usr/bin/env python3
"""Set up the GA4, Search Console, Tag Manager and Google Ads MCP servers on this machine.

    python scripts/setup-google-mcp.py              log in, test all four APIs, register the servers
    python scripts/setup-google-mcp.py --check      only test the login that is already there

One Google login serves all four. Safe to re-run, and re-running is the fix when the login
expires. Guide: docs/google-mcp.md. No secret is ever printed.
"""
import argparse
import json
import os
import shutil
import subprocess
import sys
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path

PROJECT = "claude-490414"
ADS_API = "v26"  # Google retires each version after about a year; google-ads-mcp 0.0.7 uses v26 too
CLIENT_FILE = Path.home() / ".config" / "google-ads" / "client.json"

AUTH = "https://www.googleapis.com/auth/"
SCOPES = [AUTH + s for s in (
    "analytics.readonly",
    "webmasters.readonly",
    "adwords",
    "cloud-platform",
    "tagmanager.readonly",
    "tagmanager.edit.containers",
    "tagmanager.edit.containerversions",
    "tagmanager.publish",
    "tagmanager.delete.containers",
    "tagmanager.manage.users",
    "tagmanager.manage.accounts",
)]


def adc_path():
    if os.environ.get("CLOUDSDK_CONFIG"):
        base = Path(os.environ["CLOUDSDK_CONFIG"])
    elif os.name == "nt":
        base = Path(os.environ["APPDATA"]) / "gcloud"
    else:
        base = Path.home() / ".config" / "gcloud"
    return base / "application_default_credentials.json"


def tool(name):
    path = shutil.which(name)
    if not path:
        sys.exit(f"Missing program: {name}. See 'Install first' in docs/google-mcp.md.")
    return path


def login(client_file):
    if not client_file.is_file():
        sys.exit(f"Missing {client_file}. Ask @chriskke for client.json and save it there.")
    print("Opening the browser. Sign in with the Blueprint agency account and tick every box.", flush=True)
    result = subprocess.run([tool("gcloud"), "auth", "application-default", "login",
                             "--scopes", ",".join(SCOPES), f"--client-id-file={client_file}"])
    if result.returncode:
        sys.exit("The Google login did not finish. Nothing was registered. Run this again.")


def error_message(status, text):
    try:
        payload = json.loads(text)
        payload = payload[0] if isinstance(payload, list) else payload
        error = payload["error"]
        if isinstance(error, str):
            return f"HTTP {status}: {error}: {payload.get('error_description', '')}"
        details = [e.get("message", "") for d in error.get("details", []) for e in d.get("errors", [])]
        return f"HTTP {status}: " + " / ".join([error.get("message", ""), *details])
    except (ValueError, KeyError, IndexError, AttributeError, TypeError):
        return f"HTTP {status}: {text[:200]}"


def call(url, token=None, form=None, body=None, headers=None):
    """Return (reply, None) or (None, error message)."""
    data = None
    headers = dict(headers or {})
    if form:
        data = urllib.parse.urlencode(form).encode()
    elif body:
        data = json.dumps(body).encode()
        headers["Content-Type"] = "application/json"
    if token:
        headers["Authorization"] = "Bearer " + token
    try:
        with urllib.request.urlopen(urllib.request.Request(url, data=data, headers=headers), timeout=30) as reply:
            return json.load(reply), None
    except urllib.error.HTTPError as e:
        return None, error_message(e.code, e.read().decode(errors="replace"))
    except (urllib.error.URLError, TimeoutError) as e:
        return None, str(e)


def load_credentials():
    path = adc_path()
    if not path.is_file():
        sys.exit("No Google login on this machine yet. Run this without --check.")
    creds = json.loads(path.read_text(encoding="utf-8"))
    if creds.get("type") != "authorized_user":
        sys.exit(f"{path} is not a personal Google login. Run this without --check.")
    reply, error = call("https://oauth2.googleapis.com/token", form={
        "client_id": creds["client_id"], "client_secret": creds["client_secret"],
        "refresh_token": creds["refresh_token"], "grant_type": "refresh_token"})
    if error:
        sys.exit(f"The saved Google login does not work ({error}). Run this without --check.")
    granted = reply.get("scope", "").split()
    missing = [s.removeprefix(AUTH) for s in SCOPES if s not in granted]
    if missing:
        sys.exit("The login is missing: " + ", ".join(missing) + ". Log in again and tick every box.")
    return creds, reply["access_token"]


def check(token):
    """Read real data from each API: 'Connected' in Claude Code only proves a program starts."""
    results = []

    def report(name, items, error):
        results.append(not error)
        print(f"  {'FAIL' if error else 'OK  '} {name}: {error or ', '.join(items) or 'no accounts visible'}")

    data, error = call("https://analyticsadmin.googleapis.com/v1beta/accountSummaries?pageSize=200", token)
    report("GA4", [a["displayName"] for a in (data or {}).get("accountSummaries", [])], error)

    data, error = call("https://searchconsole.googleapis.com/webmasters/v3/sites", token)
    report("GSC", [s["siteUrl"] for s in (data or {}).get("siteEntry", [])], error)

    data, error = call("https://tagmanager.googleapis.com/tagmanager/v2/accounts", token)
    report("GTM", [a["name"] for a in (data or {}).get("account", [])], error)

    # Listing accounts works even while Google restricts the project to test accounts,
    # so the Ads check has to read a real client's data.
    # Clients share their accounts with the agency login directly, not through our manager account.
    # Sending a login-customer-id makes Google refuse every one of them.
    ads = f"https://googleads.googleapis.com/{ADS_API}"
    data, error = call(f"{ads}/customers:listAccessibleCustomers", token)
    names, refusal = [], None
    for resource in (data or {}).get("resourceNames", []):
        found, problem = call(f"{ads}/{resource}/googleAds:search", token, body={
            "query": "SELECT customer.descriptive_name, customer.manager FROM customer"})
        if not problem:
            customer = found["results"][0]["customer"]
            if customer.get("manager"):
                continue
            _, problem = call(f"{ads}/{resource}/googleAds:search", token, body={
                "query": "SELECT campaign.id FROM campaign LIMIT 1"})
        if problem:
            refusal = problem  # closed accounts stay in the list and always refuse
        else:
            names.append(customer.get("descriptiveName", resource))
    report("Ads", names, error or (None if names else refusal))
    return all(results)


def register(creds):
    adc = str(adc_path())
    servers = {
        "analytics-mcp": (
            {"GOOGLE_APPLICATION_CREDENTIALS": adc, "GOOGLE_PROJECT_ID": PROJECT},
            ["uvx", "analytics-mcp@1.1.1"]),
        "gsc-mcp": (
            {"GSC_CREDENTIALS_PATH": adc, "GSC_SKIP_OAUTH": "true"},
            ["uvx", "mcp-search-console==0.6.0"]),
        # Stape's code, but run locally on our own Google project: the 10,000 requests a day are
        # ours alone. Their hosted server shares one allowance between all of its users.
        "gtm-mcp-server": (
            {"GOOGLE_CLIENT_ID": creds["client_id"], "GOOGLE_CLIENT_SECRET": creds["client_secret"],
             "GOOGLE_REFRESH_TOKEN": creds["refresh_token"]},
            ["npx", "-y", "google-tag-manager-mcp-server@7.0.0"]),
        "google-ads-mcp": (
            {"GOOGLE_APPLICATION_CREDENTIALS": adc, "GOOGLE_PROJECT_ID": PROJECT,
             "GOOGLE_CLOUD_PROJECT": PROJECT},
            ["uvx", "google-ads-mcp==0.0.7"]),
    }
    claude = tool("claude")
    for name, (env, command) in servers.items():
        # Download now. Claude Code gives a server 30 seconds to start, and stopping npx halfway
        # through a download leaves a broken cache that fails on every later start.
        package = command[-1]
        fetch = (["npx", "-y", f"--package={package}", "--", "node", "--version"] if command[0] == "npx"
                 else ["uvx", "--from", package, "python", "--version"])
        if subprocess.run([tool(fetch[0]), *fetch[1:]], capture_output=True).returncode:
            sys.exit(f"Could not download {package}. Check the internet connection and run this again.")
        subprocess.run([claude, "mcp", "remove", name, "-s", "user"], capture_output=True)
        flags = [part for key, value in env.items() for part in ("-e", f"{key}={value}")]
        result = subprocess.run([claude, "mcp", "add", "--scope", "user", name, *flags, "--", *command],
                                capture_output=True)
        if result.returncode:
            # Not echoing its output: it can contain the login.
            sys.exit(f"Could not add {name} to Claude Code.")
        print(f"  added {name}")


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--check", action="store_true", help="only test the existing login")
    args = parser.parse_args()

    if not args.check:
        for name in ("claude", "uvx", "npx"):
            tool(name)
        login(CLIENT_FILE)
    creds, token = load_credentials()
    print("Reading real data from each API:")
    ok = check(token)
    if not args.check:
        print("Adding the servers to Claude Code:")
        register(creds)
        print("Restart Claude Code to load them.")
    if not ok:
        sys.exit("At least one API failed above. See 'If something fails' in docs/google-mcp.md.")


if __name__ == "__main__":
    main()
