# Google MCP servers: GA4, Search Console, Tag Manager, Google Ads

Gives Claude Code on your own machine access to the Blueprint agency's Google data. One Google
login serves all four, and they work in every project, not only this repo.

| For | Server name | Package | Who makes it |
|---|---|---|---|
| GA4 | `analytics-mcp` | [`analytics-mcp`](https://github.com/googleanalytics/google-analytics-mcp) | Google |
| Google Ads | `google-ads-mcp` | [`google-ads-mcp`](https://github.com/googleads/google-ads-mcp) | Google |
| Search Console | `gsc-mcp` | [`mcp-search-console`](https://github.com/AminForou/mcp-gsc) | Community; Google has no announced one |
| Tag Manager | `gtm-mcp-server` | [`google-tag-manager-mcp-server`](https://github.com/stape-io/google-tag-manager-mcp-server) | Stape; Google has none |

All four run on your machine against our own Google Cloud project, `claude-490414`. Do not swap
Tag Manager for Stape's hosted server (`gtm-mcp.stape.io`): all of its users share one daily
allowance of 10,000 requests, and it ran out on us on 2026-12-12.

These replace `ga4.teeko.ai/mcp` and `gsc.teeko.ai/mcp` for Claude Code.

## Set up a new machine

### 1. Install first

You need Claude Code, Python 3.11 or newer, and these three:

| Program | Windows | macOS |
|---|---|---|
| `gcloud` | `winget install Google.CloudSDK` | `brew install --cask google-cloud-sdk` |
| `uvx` | `winget install astral-sh.uv` | `brew install uv` |
| `npx` | `winget install OpenJS.NodeJS.LTS` | `brew install node` |

Open a new terminal afterwards, or the programs will not be found.

### 2. Save the credentials file

Ask @chriskke for **`client.json`**. Save it as:

- Windows: `C:\Users\<you>\.config\google-ads\client.json`
- macOS: `~/.config/google-ads/client.json`

Never commit it. You also need to be able to sign in to the Blueprint agency Google account.

### 3. Run the script

From the root of this repo (`python3` on macOS):

```bash
python scripts/setup-google-mcp.py
```

A browser opens. Sign in with the **Blueprint agency account**, not your own. If Google says it
has not verified the app, that is our own app: click **Continue**. Tick **every** box.

The script then reads real data from each API and adds the four servers to Claude Code.

### 4. Restart Claude Code

Type `/mcp`. All four should say connected. If one timed out, reconnect it from `/mcp`.

## If something fails

Test the login at any time, without changing anything:

```bash
python scripts/setup-google-mcp.py --check
```

| You see | Do this |
|---|---|
| `invalid_grant`, or everything stopped after about a week | Run step 3 again, then restart Claude Code. See "The 7-day limit" |
| `The login is missing: …` | A box was not ticked. Run step 3 again |
| `Missing program: …` | Step 1, then open a new terminal |
| A client is not in the list | The agency account has no access to it. The client has to grant it in GA4, Search Console, Tag Manager or Ads |
| `… has not been used in project … or it is disabled` | That API is switched off in our Google Cloud project. Open the link in the message and click **Enable**, once for everyone |
| `Version v… is deprecated` on Ads | Raise `ADS_API` at the top of the script |
| `gtm-mcp-server` never connects, with `ENOENT … _npx … package.json` | Its download was cut off. Delete the folder named in the message and run step 3 again |
| `… only approved for use with test accounts` on Ads | See "Google Ads access" |

Claude Code saying "connected" only means the program started. `--check` is the real test.

### The 7-day limit

While our Google app is in **Testing**, Google ends every login after 7 days. Publishing the app
stops that: [Google Auth Platform → Audience](https://console.cloud.google.com/auth/audience?project=claude-490414)
→ **Publish app**. The button is greyed out until the Branding page there is complete. Log in once
more after publishing, because a login made before it keeps its 7-day limit.

### Google Ads access

Google approves the Cloud project for Ads data separately from the login. Ours can read real client
campaigns (checked 2027-01-01). If that stops, it lists the accounts but refuses their data; apply on the
[Google Ads API page](https://console.cloud.google.com/apis/api/googleads.googleapis.com/overview?project=claude-490414).

Clients share their Ads accounts with the agency login directly, not through our manager account
(`2119663229`, which has none under it). Do not set `GOOGLE_ADS_LOGIN_CUSTOMER_ID` to it: Google then
refuses every client.

## What the login can do

It can **read** GA4 and Search Console. It can **change** Google Ads and Tag Manager, including
publishing and deleting containers, and it covers the agency account's Google Cloud projects. Treat it like a password.

It is stored in two places on your machine, neither of them in this repo: gcloud's
`application_default_credentials.json`, and Claude Code's own `.claude.json` (Tag Manager cannot
read gcloud's file, so it gets a copy). Re-running the script refreshes both.

When someone leaves, remove the app at <https://myaccount.google.com/connections> on the agency
account. That signs out **everyone's** machine, so the rest run step 3 again.
