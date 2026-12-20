# A client on Microsoft 365 asks us to host their mail and keep the old mail. Can we, and should we?

Researched 2026-12-09. Nothing was changed: no server, no DNS, no commit. The client's domain was given
as "gracebashan.my". **That name does not exist** (§0), so read every "the client" below as
"whichever domain they actually mean".

Primary sources only: Microsoft Learn, Microsoft Support, Stalwart's docs (stalw.art), its GitHub
(changelog pinned to tag **v0.16.21**, the version we run, and compared with `main`, which is at
1.2.4), imapsync's official FAQ, and libpst. Claims about our own platform carry a repo path. Live
probes run from a laptop on 2026-12-09 are marked **(probed)**. **I could not reach `bp-bpvps1`**:
this laptop is on another tailnet, so SSH timed out and disk free on bpvps1 is **unverified**.

Source pins:
- Our platform: `stalwartlabs/stalwart:v0.16.21` (`vps/bpvps1/stacks/stalwart/docker-compose.yml`).
  Changelog: <https://github.com/stalwartlabs/stalwart/blob/v0.16.21/CHANGELOG.md>.
- Upstream now: Stalwart **1.2.4** (2026-12-07). 1.0.0 came out 2026-10-26 and 1.2.0 on 2026-11-23
  (<https://github.com/stalwartlabs/stalwart/blob/main/CHANGELOG.md>).
- imapsync `FAQ.Office365.txt` v1.70, 2025-12-09.

---

## TL;DR

**Check the domain before anything else.** `gracebashan.my` returns NXDOMAIN. The closest real
domain, **`gracebashan.com`, is not on Microsoft 365 at all.** Its MX is its own cPanel/Dovecot
server at MSC Hosting, its SPF has no Microsoft include, and Microsoft's login service says no
Entra tenant has verified it (§0). "We use Outlook" most likely means the **Outlook app** on top of
ordinary IMAP or POP hosting. If so, moving them to us is easy (§2.6). Find out which domain, and
which protocol, before quoting anything.

**Q1. Can they keep Microsoft 365 / Outlook while their mail is "on our VPS"?**
- **Not Microsoft 365 itself.** Exchange Online mailboxes live only in Microsoft's datacentres.
  Exchange hybrid needs an on-premises **Exchange Server** (2013/2016/2019/SE), and Stalwart is not
  one. The only real mixed setup is a **split domain**: some users stay on M365, some come to us,
  via an Internal-relay accepted domain plus an outbound connector. It works, but they keep paying
  Microsoft and gain nothing except a staged migration.
- **The Outlook app: yes, as an IMAP account, with limits.** Our Stalwart 0.16.21 speaks IMAP, SMTP,
  JMAP, CalDAV and CardDAV, and answers Outlook's Autodiscover with IMAP settings **(probed)**. It
  does **not** speak Exchange ActiveSync, EWS or MAPI. So Outlook sees a plain mail account. Calendar
  and contacts in classic Outlook stay local ("This computer only"), and there are no shared
  mailboxes, delegates or free/busy. Calendars and contacts work in our webmail and in any
  CalDAV/CardDAV client (Apple, Thunderbird, phones), but not natively in Outlook.
- **That changes with Stalwart 1.2** (2026-11-23). It adds MAPI over HTTP, EWS and ActiveSync, so
  **classic Outlook for Windows and Outlook for Mac connect as if to Exchange**. The new Outlook for
  Windows and Outlook mobile do not work with it, as with any self-hosted server. But 1.x **cannot
  be upgraded to in place from 0.16**. It needs `stalwart-migrate` into a new store, and the Exchange
  features are two weeks old. That is a platform project for all three existing domains, not a
  client onboarding step.

**Q2. Can we move all their mailboxes from Exchange Online into Stalwart and keep the old mail?**
**Yes for mail. Partly for calendars and contacts.**
- Mail goes over IMAP with OAuth2. Basic auth is permanently off in Exchange Online, so we need an
  Entra app with `IMAP.AccessAsApp`, a service principal registered in Exchange, and
  `Add-MailboxPermission` per mailbox. Then **imapsync** with `--oauthaccesstoken1` runs in a
  pre-sync pass and again as a delta at cutover. It keeps folders, flags, read state and dates.
  Microsoft throttles it to roughly 3,600 messages or about 300 MB per mailbox per hour (imapsync's
  figures; Microsoft publishes none).
- Calendars and contacts do not travel over IMAP. Export them to ICS/VCF, or to PST and convert
  with `readpst`, and load them over CalDAV/CardDAV, which 0.16.21 supports. Stalwart's own
  **Vandelay** importer reads mail, calendars and contacts straight from Graph, but its migration
  mode targets Stalwart **1.2+**. Its per-account export "works with any JMAP server", but that is
  untested against 0.16.21.
- Teams, OneDrive, shared-mailbox permissions, delegates, rules and the online archive do not carry
  over to 0.16.21.

**Recommendation:**
- **If they really are on M365 and use more than mail** (calendars, Teams, shared mailboxes,
  phones on Outlook mobile), **keep them on M365** and offer to manage it.
- **If they are on cPanel hosting** with the Outlook app on IMAP (the likely case), **moving them
  onto our platform is a normal onboarding** (`onboard-mail-domain`) plus an imapsync copy with
  passwords.
- **If they are on POP**, the history may exist only in local Outlook files on each PC (§2.6).

---

## 0. Which domain, and is it really Microsoft 365?

All lookups **(probed)** against 1.1.1.1 / 8.8.8.8 on 2026-12-09:

| Name | Result |
|---|---|
| `gracebashan.my`, `.com.my`, `.org.my`, `.edu.my`, `.org`, `.net`, `.sg`, `gracebashanchurch.my/.org` | **NXDOMAIN** |
| `gracebashan.com` | Exists. NS `ns101/ns102.mschosting.com`. **MX `0 gracebashan.com`**, i.e. `103.6.196.134`, which is also `mail.` and `autodiscover.` |
| `gracebashan.com` SPF | `v=spf1 a mx ip4:110.4.40.1/24 … include:se.mschosting.online -all`, **no `include:spf.protection.outlook.com`** |
| `103.6.196.134:993` | `* OK [CAPABILITY IMAP4rev1 … AUTH=PLAIN AUTH=LOGIN] Dovecot ready.`, cert `*.gracebashan.com` (Let's Encrypt). Ports 110/143/995 also open, and `:2096` (the cPanel webmail port) answers 200 |
| `login.microsoftonline.com/getuserrealm.srf?login=…@gracebashan.com` | `"NameSpaceType":"Unknown"`. No Entra tenant has this domain verified (the `.well-known/openid-configuration` lookup says `AADSTS90002: Tenant … not found`) |

So **`gracebashan.com` mail is on a shared cPanel host (Dovecot), not Exchange Online.** Either the
client means a different domain, or "Microsoft 365 / Outlook" means the Outlook program (often
bundled with a Microsoft 365 Apps licence) pointed at that cPanel mailbox. Each case changes Q2
completely, so ask before scoping:

1. The exact domain, and who hosts its DNS (`dig NS`). Step 2 of `onboard-mail-domain` writes the
   records wherever the NS points.
2. Whether their Outlook account type is **Microsoft 365/Exchange**, **IMAP** or **POP**.
   Outlook → File → Account Settings shows the Type column.

---

## 1. Q1: keep Outlook / Microsoft 365 while hosted by us?

### 1.1 Microsoft 365 mailboxes cannot live on our VPS. Here is what "hybrid" actually means.

| Option | What it needs | Works with Stalwart? | Worth it? |
|---|---|---|---|
| **Exchange hybrid** (Hybrid Configuration Wizard, cross-premises free/busy, mailbox moves) | An on-premises **Exchange Server** organisation: "Exchange 2016 and newer: At least one Mailbox server", latest CU, Entra Connect, and Autodiscover pointing at the on-prem Exchange (<https://learn.microsoft.com/en-us/exchange/hybrid-deployment-prerequisites>, updated 2026-10-13) | **No.** The wizard checks Exchange versions, and Stalwart is not Exchange | No |
| **Split domain / shared address space**: MX stays at Microsoft, accepted domain set to **Internal relay**, outbound connector to `mail.blueprintdigital.my` | "Email is delivered to known recipients in Office 365 or is relayed to your own email server if the recipients aren't known… you must create a connector" (<https://learn.microsoft.com/en-us/exchange/mail-flow-best-practices/manage-accepted-domains/manage-accepted-domains>) | **Yes in principle**: Stalwart is just "your own email server" receiving SMTP. Not tested | Only as a **staged migration** (move users in batches) or to put a few cheap mailboxes beside licensed ones. They keep paying Microsoft, and the two halves share no calendar, free/busy or global address list |
| **MX at us, relaying unknown users on to M365** (the reverse) | Stalwart routing unknown local recipients to a smarthost | **Unverified** on 0.16.21 | Same as above, with the inbound spam filtering moved to us |

**No form of hybrid makes Microsoft 365 "hosted on our VPS".** Hybrid always means some mailboxes
on Microsoft and some here.

### 1.2 The Outlook app against our Stalwart 0.16.21: what works today

What our server offers (repo: `vps/bpvps1/stacks/stalwart/README.md`; `docs/mail/staff-mail-setup.md`):
IMAP 993 and SMTP 465, implicit TLS only, with "587/143/110 dead ports". JMAP. Webmail (Bulwark,
with calendar and contacts). One shared host name, `mail.blueprintdigital.my`, for every domain.

**(probed)** on `https://mail.blueprintdigital.my`:
- `/.well-known/caldav` and `/.well-known/carddav` return 307 to `/dav/cal` and `/dav/card`, which
  answer 401 (live, needs auth).
- `POST /autodiscover/autodiscover.xml` returns an Outlook POX response with `<Type>IMAP</Type>
  … mail.blueprintdigital.my … 993`.
- `/.well-known/autoconfig/mail/config-v1.1.xml` returns IMAP, POP and SMTP plus a `caldav` block.
- `/Microsoft-Server-ActiveSync/` returns **404**.

On v0.16.21, CalDAV, CardDAV and WebDAV have existed since 0.12.0, JMAP for Calendars and Contacts
since 0.14.0, and "MS Autodiscover V2" since 0.16.0. **No ActiveSync, EWS or MAPI entry exists up to
0.16.21** (<https://github.com/stalwartlabs/stalwart/blob/v0.16.21/CHANGELOG.md>). They first appear
in 1.2.0 (§1.3).

| Client | Against Stalwart 0.16.21 | What they lose compared with Exchange |
|---|---|---|
| **Classic Outlook for Windows** | IMAP + SMTP; Autodiscover pre-fills it **(probed)** | An IMAP account's Calendar, Contacts and Tasks live in the local `.ost` and are lost if the account is removed (Microsoft KB 3062835, <https://learn.microsoft.com/en-us/previous-versions/troubleshoot/outlook/contact-and-calendar-items-lost>). No native CalDAV/CardDAV: no Microsoft page documents it, so calendar sync needs a third-party add-in (**unverified**). No shared mailboxes, delegates, free/busy, global address list, or server-side rules created from Outlook |
| **New Outlook for Windows** | IMAP is "Available" (<https://support.microsoft.com/office/new-and-classic-outlook-for-windows-feature-comparison-de453583-1e76-48bf-975a-2e9cd2ee16dd>) | Microsoft-cloud sync of third-party accounts is listed only for Gmail and Yahoo here (<https://support.microsoft.com/en-us/outlook/getstarted/sync-your-account-in-outlook-to-the-microsoft-cloud>). Whether IMAP is relayed through Microsoft is **unverified**. Mail only |
| **Outlook for iOS / Android** | IMAP, **synced through Microsoft's cloud**: "a copy of your email, calendar, and contacts will be synchronized between your email provider and Microsoft data centers… IMAP only supports mail" (same page) | Mail only. And a copy of the client's mail sits at Microsoft anyway |
| **Outlook for Mac** | IMAP (not separately verified) | Same as classic |
| **Apple Mail / Calendar / Contacts, Thunderbird, Android DAV apps** | IMAP + **CalDAV + CardDAV**: the full set | Nothing Exchange-specific |
| **Our webmail** (`webmail.blueprintdigital.my` or a vanity `webmail.<client>`) | Mail, calendar, contacts | Nothing; this is what `staff-mail-setup.md` calls "the normal way" |

### 1.3 Stalwart 1.2 speaks Exchange, but we are on 0.16.21

1.2.0 (2026-11-23) adds, **disabled by default**, "Exchange Web Services (EWS)…; MAPI over HTTP
(EMSMDB and NSPI) for Outlook for Windows in online and cached mode…; Exchange ActiveSync 14.1 and
16.1…; Autodiscover (POX, SOAP and JSON v2)". Its notes add "Basic and OAuth authentication; NTLM and
Kerberos are not supported" (<https://github.com/stalwartlabs/stalwart/blob/main/CHANGELOG.md>).
Stalwart's announcement says:
- Classic Outlook 2016+ and Outlook for Mac work.
- "The new Outlook does not work with Stalwart, and it does not work with any self-hosted server,
  Exchange included."
- Outlook mobile needs "a hybrid Exchange Online setup".
- There are no public folders, archive mailboxes or MDM.
- It is in the AGPL Community edition.

(<https://stalw.art/blog/microsoft-exchange-replacement/>)

What it would take for us:
- **1.x cannot be reached by a binary swap.** "A Stalwart 0.16 deployment cannot be upgraded in
  place, because Stalwart 1.0 cannot open a 0.16 data store." The source must first be on
  **0.16.27**. Then `stalwart-migrate prepare / run / run --final` copies into a **new empty store**
  ("room for a second copy of the data store"). The final run needs 0.16 stopped. OAuth tokens are
  not migrated, and DAV clients re-download
  (<https://stalw.art/docs/install/upgrade/from-0-16/>).
- The repo already treats this as a deliberate crossing. It says "an unattended `up -d` must not
  cross a major (1.0) with a data migration", and the next bump "needs a throwaway" canary because
  bpvps2 is gone (repo: `vps/bpvps1/stacks/stalwart/README.md`, "Gotchas", "Ops").
- The Exchange code is very new. The 1.2.1 to 1.2.4 entries are mostly MAPI and ActiveSync fixes,
  such as "MAPI: classic Outlook can accept meeting requests" and "ActiveSync: SendMail… accept a raw
  `message/rfc822` body… so Outlook for iOS and Android can send mail" (main CHANGELOG).
- Every runbook in this repo (`mail-inventory.py`, `x:` shapes, backup drill) was written for
  0.16. 1.0 renamed settings objects (`SCHEMA_CHANGES.md`, linked from the 1.0.0 entry).

**So "Outlook as if it were Exchange" is possible on our platform, but only after a 0.16 → 1.2
migration of the whole mail platform.** Decide that on its own merits (all three existing domains
move with it), and canary it, rather than doing it to win one client.

---

## 2. Q2: migrating from Exchange Online with the history

### 2.1 Getting IMAP access to Exchange Online (Microsoft Learn)

- **Basic auth is gone for good**: "Basic authentication is now disabled in all tenants… no one
  (you or Microsoft support) can re-enable Basic authentication in your tenant" (EAS, POP, IMAP, EWS,
  Autodiscover…). <https://learn.microsoft.com/en-us/exchange/clients-and-mobile-in-exchange-online/deprecation-of-basic-authentication-exchange-online>
  (updated 2026-07-16). App passwords die with it.
- **IMAP per mailbox** is on by default: "Support for Outlook on the web and MAPI, POP3, and IMAP4
  email clients is enabled by default". Toggle it in EAC → Mailbox → Manage email apps, or with
  `Set-CASMailbox`. <https://learn.microsoft.com/en-us/exchange/recipients-in-exchange-online/manage-user-mailboxes/managing-email-apps-for-user-mailboxes>.
  Check it is still on, because tenants sometimes switch it off.
- **OAuth2, two ways**
  (<https://learn.microsoft.com/en-us/exchange/client-developer/legacy-protocols/how-to-authenticate-an-imap-pop-smtp-application-by-using-oauth>):
  - **Delegated, one user at a time**: scope `https://outlook.office.com/IMAP.AccessAsUser.All`
    (+ `offline_access`), by auth-code or device-code flow. Each user (or we, with their password)
    signs in once.
  - **Application (client credentials), no user passwords**. This is the right one for an
    admin-run migration:
    1. Register an Entra app. API permissions → *APIs my organization uses* → "Office 365 Exchange
       Online" → **Application** → `IMAP.AccessAsApp`. Grant admin consent.
    2. `Connect-ExchangeOnline`, then `New-ServicePrincipal -AppId <app id> -ObjectId <object id>`.
       It must be the **Enterprise application** object ID: "**not** the Object ID from the Overview
       page of the App Registrations node".
    3. Per mailbox: `Add-MailboxPermission -Identity <mailbox> -User <service principal id>
       -AccessRights FullAccess`.
    4. Token request with `scope=https://outlook.office365.com/.default`. Authenticate with
       `AUTHENTICATE XOAUTH2 base64("user=<mailbox>^Aauth=Bearer <token>^A^A")`.
  - **Shared mailboxes**: with a user token, "replace the userName field… with the email address of
    the shared mailbox".

### 2.2 Tools

| Tool | Status for us | Notes |
|---|---|---|
| **imapsync** (EXO → Stalwart IMAP) | **Recommended for mail** | `--office1` expands to `--host1 outlook.office365.com --ssl1 --exclude "^Files$"`. The token goes in `--oauthaccesstoken1 <file>`; imapsync does not fetch tokens itself, its `oauth2_imap` helper does. "The Office365 access token lasts only one hour; Office365 cuts the connection", so refresh the token file about every 30 min; imapsync re-reads it on reconnect. Shared mailboxes: `--user1 "user@x\shared@x"`. (<https://imapsync.lamiral.info/FAQ.d/FAQ.Office365.txt>, <https://imapsync.lamiral.info/oauth2/oauth2_imap/README_oauth2.txt>, <https://imapsync.lamiral.info/FAQ.d/FAQ.XOAUTH2.txt>). imapsync with an **app-only** token: Microsoft documents app-only XOAUTH2 for any client, and imapsync's FAQ says "global authentication" works via GitHub issue #250. The exact combination is **unverified**, so pilot it on one mailbox |
| **Vandelay** (Stalwart's importer/exporter) | **Not for 0.16.21 as-is** | Its `migrate` mode for M365 reads the tenant over Graph with application permissions (`Mail.Read`, `Calendars.Read`, `Contacts.Read`, `MailboxSettings.Read`, `Files.Read.All`…). It moves mail, calendars, contacts, OneDrive files, auto-reply and inbox rules; shared mailboxes become groups. It does not move passwords, Send-As/FullAccess, forwarding, M365 group content, the online archive or public folders (<https://stalw.art/docs/migration/sources/microsoft-365/>). But "**The target is Stalwart 1.2 or later**". Only the per-account `import`/`export` "work with any JMAP server" (<https://github.com/stalwartlabs/vandelay>), so `vandelay import graph` followed by `vandelay export` into 0.16.21 is **unverified**. Strong option if we move to 1.2 |
| **`stalwart-cli import messages`** (mbox/Maildir) | **Gone** | Documented for 0.15 (<https://stalw.art/docs/0.15/management/cli/import/maildir/>). 0.16.0 "rewritten from the ground up to use the JMAP management API" (v0.16.21 CHANGELOG). The current CLI README has `snapshot`/`apply` for settings, not mail import (<https://github.com/stalwartlabs/cli>). The server's `--import` is a whole-store restore, not a mailbox importer (repo: `docs/backup-restore.md`, "The mail store") |
| **PST route** | Fallback, and the route for calendars and contacts | **Purview eDiscovery export**: one PST per mailbox, PSTs of 1–10 GB, packages "expire 14 days after you create the export", and "assign the eDiscovery user a Microsoft 365 Enterprise E3 or E5 license" (<https://learn.microsoft.com/en-us/purview/edisc-search-export>). Most small-business tenants (Business Basic/Standard) won't have E3/E5. Otherwise use **classic Outlook → Import/Export → .pst**, which includes mail, contacts and calendar; **new Outlook exports email only** ("Calendar and contacts items saved in .pst files is not available in new Outlook") (<https://support.microsoft.com/en-us/office/export-emails-contacts-and-calendar-items-to-outlook-using-a-pst-file-14252b52-3075-4e9b-be4e-ff9ef1068f91>). Then `readpst -r` gives an mbox per folder, `-cv` gives vCard contacts, and appointments go into a `calendar` file (<https://www.five-ten-sg.com/libpst/rn01re01.html>). Load mail by IMAP APPEND, since there is no mbox importer on 0.16.21 (above). PST-to-mbox loses IMAP flags fidelity (**unverified** detail) |

### 2.3 What carries over

| Item | Into Stalwart 0.16.21 | How |
|---|---|---|
| Mail, folders, read/flagged state, received dates | **Yes** | imapsync (IMAP `INTERNALDATE` and flags) |
| Messages over our size limit | **Check** | Exchange allows up to 150 MB (<https://learn.microsoft.com/en-us/office365/servicedescriptions/exchange-online-service-description/exchange-online-limits>). Our Stalwart max-message size was **not checked** |
| Calendars | **Yes, by hand per user** | Export ICS (or PST → readpst), then PUT to `/dav/cal/…` or import in Bulwark. Recurrences and attendees are not round-trip tested |
| Contacts | **Yes, by hand per user** | VCF to CardDAV |
| Tasks, notes | Mostly **no** | Classic Outlook IMAP keeps them locally only |
| Shared mailboxes | As a **normal account** plus shared credentials | 0.16.21 has no Exchange-style FullAccess/Send-As grants via Outlook |
| Server rules, auto-reply, junk lists | **Recreate** | Sieve / webmail. Structured `x:MailRule` arrives only in 1.2 |
| Distribution lists | **Recreate** | Stalwart groups |
| Teams chats, OneDrive/SharePoint files, online archive, public folders | **No** | Not mail. They stay with Microsoft or get exported separately |
| Passwords | **No** | New temporary passwords per `docs/mail/staff-mail-setup.md` (repo) |

### 2.4 Size, throughput, storage, backups

- **Throttling** (imapsync's figures; Microsoft does not publish an IMAP limit, so this is
  **unverified** from Microsoft): "3600 messages per hour (22 July 2021)", "about 300MB of throughput
  per user per hour", and "the removal of the limits is no longer possible" (2025). Budget **~1 hour
  per 300 MB per mailbox**. Mailboxes run in parallel because the limit is per user. A 10 GB mailbox
  is about 1.5 days of pre-sync. Use `--maxbytespersecond 83333` / `--maxmessagespersecond 1` as
  the FAQ suggests (<https://imapsync.lamiral.info/FAQ.d/FAQ.Office365.txt>).
- **Their side**: Business Basic/Standard user mailboxes now go up to 100 GB, archives 50 GB (Exchange
  Online limits page above, updated 2026-11-23). A single mailbox could exceed everything we hold
  today.
- **Our side** (repo):
  - bpvps1 is 2 vCPU / 8 GB / **100 GB** (`docs/research/serverless-vs-vps-scaling.md`).
  - The whole platform today is 24 accounts, ~8.4 GB (`docs/mail/README.md`,
    `platform-inventory-2026-09-14-…`). The store volume was 7.3 GB (`docs/monitoring.md`).
  - The restore drill needs ~7.5 GB of scratch, a full restore "~15 GB free" (stalwart README), and
    a 1.x migration needs a second full copy.
  - Disk free right now: **unverified** (no SSH). Rule of thumb: the client's total plus 2× the new
    store size must fit, and `disk-warning` fires at 80% (`docs/monitoring.md`).
- **Backups** (repo: `docs/backup-restore.md`, "The mail store"): the nightly 04:30 KL `mail-store`
  job **stops Stalwart** (4 s measured; worst case ~13 min). The warm pass reads the whole volume
  while mail runs, and the stopped pass only copies new files. A large import makes that night's
  real pass bigger, so **avoid running an import across 04:30**. Take `docker exec backup
  /app/bin/backup.sh mail-store` before the import, as "Before a migration or an import" asks.
  R2 storage grows with the client.

### 2.5 Cutover outline (Exchange Online → bpvps1)

1. **Inventory with them**: mailbox count and sizes (`Get-EXOMailboxStatistics`), shared mailboxes,
   distribution lists, forwarding, who uses calendar sharing, Teams or OneDrive, and which Outlook
   each person runs.
2. **Before cutover**:
   - Back up first (`backup.sh mail-store`, §2.4).
   - `onboard-mail-domain` steps 1, 3, 4 and 5 (domain, optional vanity webmail, branding,
     accounts), from `.claude/skills/onboard-mail-domain/SKILL.md`.
   - Set up the Entra app (§2.1).
   - Run the **imapsync pre-sync** per mailbox.
   - Lower the **MX TTL to 300** at least a day ahead (the skill already sets TTL 300).
3. **Cutover window**:
   - At their DNS host (unknown, §0), switch to MX `10 mail.blueprintdigital.my`, SPF
     `v=spf1 mx -all` (`~all` if a third party also sends as them), our DKIM selectors, and DMARC,
     plus the `_report._dmarc.blueprintdigital.my` consent record. That is skill step 2.
   - **Remove or replace Microsoft's `autodiscover` CNAME**. Our host answers Autodiscover with IMAP
     settings **(probed)**.
   - Then run the **imapsync delta pass**.
4. **Inside the tenant until the domain is removed**, the accepted domain is *Authoritative*.
   "Email is delivered to email addresses that are listed for recipients in Microsoft 365" (accepted
   domains page above). **Colleagues still sending from Outlook/M365 deliver to each other inside
   Exchange, not to us**, whatever the MX says. So keep the window short, then run a final delta.
5. **Remove the domain from the tenant**: move every user, group and alias to `.onmicrosoft.com`
   first. It "can take as little as five minutes… several hours up to a day"
   (<https://learn.microsoft.com/en-us/microsoft-365/admin/get-help-with-domains/remove-a-domain>).
   Until it is removed, classic Outlook may keep finding Microsoft. Its Autodiscover tries "O365 as
   priority" (step 4) before the domain's own endpoints, unless `ExcludeExplicitO365Endpoint=1` is
   set under `HKCU\Software\Policies\Microsoft\Office\16.0\Outlook\AutoDiscover`
   (<https://support.microsoft.com/en-us/help/3211279>). Either way, **each user deletes the M365
   account from Outlook and adds the IMAP account**. Profiles do not switch themselves.
6. **Verify** with `./scripts/verify-mail.sh <domain> <a real mailbox>` → `rc=0` and a new
   `scripts/verify-mail.d/<domain>.conf` (skill step 6). Compare counts against
   `scripts/mail-inventory.py` (per account) and `Get-EXOMailboxStatistics`.
7. **Keep the M365 licences ~2 weeks**, then cancel. Export anything left in OneDrive or Teams
   first.

### 2.6 If the source is really cPanel (the `gracebashan.com` case)

Most of §2.1–2.5 falls away:
- **IMAP mailboxes**: Dovecot accepts `AUTH=PLAIN` **(probed)**. imapsync needs only each user's
  password (or a cPanel-side reset), with no OAuth and no Microsoft throttling. Cutover is the same
  MX, SPF and DKIM switch at MSC Hosting's DNS (if they keep NS there), followed by a delta sync.
- **POP mailboxes**: the history may exist **only in each PC's Outlook data file**, because POP
  usually deletes from the server. Then the only source is each PC. Either use classic Outlook with
  both accounts and drag folders from the POP data file into the new IMAP account (it uploads them;
  practice, **unverified** from a primary source), or export to PST, run readpst, and IMAP APPEND.
  Ask which they use before quoting effort.

---

## 3. Risks and recommendation

| Risk | Detail |
|---|---|
| **Deliverability** | One self-hosted IP against Microsoft's sending pool. We have SPF hardfail, DKIM and DMARC, and `verify-mail.sh` checks the outbound leg through port25's verifier. But the **PTR still reads `mail.kaiteki.my`**, not `mail.blueprintdigital.my`, which is "pending" in hPanel (repo: stalwart README, "DNS"). There is one IP and no fallback relay. A new client's volume or a compromised mailbox lands on every domain we host (judgment, not measured) |
| **Feature loss** | §1.2 and §2.3: no Exchange calendar/free-busy in Outlook, no shared-mailbox permissions, no Teams or OneDrive. Users of new Outlook or Outlook mobile get mail-only IMAP, and mobile goes through Microsoft's cloud anyway |
| **Single host** | One 2 vCPU / 8 GB VPS runs mail for every client (`docs/research/serverless-vs-vps-scaling.md`). Backups are nightly with a stop (`docs/backup-restore.md`). Microsoft offers multi-site redundancy and litigation hold; we do not |
| **Version** | We are on 0.16.21 while upstream is at 1.2.4. The platform has a 1.x migration ahead of it regardless (§1.3). Onboarding a big client right before that migration doubles what has to move |
| **Commercial** | A client already paying for M365 often values Outlook/Teams integration over mailbox cost. If they use Teams or OneDrive, they keep a Microsoft subscription anyway, and moving mail alone saves only the Exchange part. Licence prices were **not researched** |

**Recommendation.**
1. **Confirm the domain and the account type first** (§0). The evidence says this is not an M365
   tenant.
2. **On cPanel with IMAP or POP**: onboard them like any client. Run `onboard-mail-domain` and an
   imapsync copy with passwords (or the PST path for POP users). Size it against bpvps1 disk free
   (check over SSH from the right tailnet), and keep the import away from the 04:30 backup.
3. **On M365 using only mail**: migrating is feasible with app-only OAuth plus imapsync, and
   calendars and contacts by ICS/VCF. Tell them in writing that Outlook becomes an IMAP client.
4. **On M365 using calendars, Teams, shared mailboxes or Outlook mobile**: **recommend they stay
   on Microsoft 365**. Revisit after our own 0.16 → 1.2 migration, which would bring classic Outlook
   and Mac back to Exchange-like behaviour (§1.3).

## 4. Open questions for the client

1. The exact domain (`gracebashan.my` does not exist; is it `gracebashan.com`?) and who runs its DNS.
2. Outlook account type: Microsoft 365/Exchange, IMAP or POP. If POP, is the history on the server
   at all?
3. Number of mailboxes, total size, and the largest mailbox.
4. Shared mailboxes, distribution lists and forwarding in use.
5. Do they use shared calendars, Teams, OneDrive/SharePoint, or Outlook mobile? Which Outlook
   (classic, new, Mac) on which machines?
6. Any other service that sends as their domain (CRM, website forms). That decides SPF `-all`
   versus `~all` (skill step 2).
7. Retention or legal-hold needs, since we have nightly snapshots only.

And for us: bpvps1 disk free (`ssh bp-bpvps1 'df -h /; docker system df -v'`), Stalwart's configured
maximum message size, and whether the 0.16 → 1.2 migration is on the roadmap before or after a new
client.
