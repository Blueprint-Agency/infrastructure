# Running Services — All VPS

Snapshot: 2026-07-21, after the pgAdmin/Portainer/webapp teardown. The two Blueprint hosts
(bpvps1, bpvps2) were re-snapshotted on 2026-09-12 after the mail consolidation (#5 / #12).
Source: `docker ps` + Traefik `Host()` labels on each VPS.

## bp-vps1-staging (`staging`) — 2 vCPU / 8GB

| Container | Image | Domain |
|---|---|---|
| traefik | traefik:v3.3 | traefik.teeko.ai |
| site-fe | (local build) | staging.teeko.ai |
| site-be | (local build) | stagingapi.teeko.ai |
| site-db | postgres:alpine | — |
| n8n-dev | n8nio/n8n:latest | stagingn8n.teeko.ai |
| n8n-db | postgres:alpine | — |
| drizzle-gateway | ghcr.io/drizzle-team/gateway:latest | stagingpg.teeko.ai |

drizzle-gateway reaches `db-site:5432` and `db-n8n:5432` in-network.

> **VPS1 outage 2026-05-10 → 2026-07-21, now fixed.** Traefik had loaded zero routes for ~2.5
> months: Docker 29.3.1 raised `MinAPIVersion` to 1.40 and Traefik v3.3 hardcodes API 1.24.
> VPS1 runs the **snap** Docker, so it has no `docker.service` — the drop-in path used on
> VPS2/VPS3 was inert here. Fixed via
> `/etc/systemd/system/snap.docker.dockerd.service.d/min-api.conf`
> (`DOCKER_MIN_API_VERSION=1.24`); `MinAPIVersion` is now 1.24 and all four VPS1 domains
> return 200. See CLAUDE.md → "Docker 29.x breaks Traefik's Docker provider".

## bp-vps2-prod (`prod1`) — 4 vCPU / 16GB — being retired (expires 2026-12-23, not renewed)

Serves nothing since 2026-11-27. The website stack moved to vps3-prod; its three containers
(`site-fe`, `site-be`, `site-db`) are **stopped, not removed**, and the `teeko-website-db`
volume holds the data as it was at the move, until the host expires. `traefik` and
`drizzle-gateway` still run but have no DNS name: `pg.teeko.ai` and `traefik-vps2.teeko.ai`
were deleted on 2026-11-27.

## bp-vps3-prod (`prod2`) — 4 vCPU / 16GB — the one Teeko host kept

Re-checked 2026-11-27 (`docker ps`, Traefik labels, `pg_stat_activity`).

| Container | Image | Domain |
|---|---|---|
| traefik | traefik:v3.3 | traefik-vps3.teeko.ai |
| site-fe | blueprintagency/teeko-website-fe:latest | teeko.ai, www.teeko.ai (www → teeko.ai is a Cloudflare redirect rule) |
| site-be | blueprintagency/teeko-website-be:latest | api.teeko.ai |
| site-db | postgres:18-alpine | — |
| waba-web | ghcr.io/blueprint-agency/teeko-waba:latest (private) | whatsapp.teeko.ai (since 2026-11-27) |
| waba-worker | ghcr.io/blueprint-agency/teeko-waba:latest (private) | — (AI replies, Meta refresh, n8n mirror, broadcasts) |
| waba-app-db | postgres:18-alpine | — (the app's own database; not `waba-db`) |
| n8n-prod | n8nio/n8n:latest | **stopped 2026-11-29** (kept, not removed). n8n.teeko.ai's TTKLIA and Meta webhook paths are served by waba-web |
| n8n-db | postgres:alpine | **stopped 2026-11-29** (kept) |
| ehailing-be | blueprintagency/ehailing-be:staging | ehailingapi.teeko.ai |
| ehailing-db | postgis/postgis:16-3.4-alpine | — |
| ehailing-redis | redis:7-alpine | — |
| ga4-mcp | blueprintagency/ga4-mcp:latest | — (internal) |
| ga4-gateway | ghcr.io/hyprmcp/mcp-gateway:0.4.0 | ga4.teeko.ai (priority 1) |
| ga4-dex | ghcr.io/hyprmcp/dex:2.44.0-alpine | ga4.teeko.ai (priority 100, OAuth paths) |
| gsc-mcp | blueprintagency/gsc-mcp:latest | — (internal) |
| gsc-gateway | ghcr.io/hyprmcp/mcp-gateway:0.4.0 | gsc.teeko.ai (priority 1) |
| gsc-dex | ghcr.io/hyprmcp/dex:2.44.0-alpine | gsc.teeko.ai (priority 100, OAuth paths) |
| drizzle-gateway | ghcr.io/drizzle-team/gateway:latest | pg3.teeko.ai |
| waba-db | postgres:alpine | **stopped 2026-11-29** (kept) |

**All 6 MCP containers are required.** `https://ga4.teeko.ai/mcp` needs ga4-mcp + ga4-gateway
+ ga4-dex; `https://gsc.teeko.ai/mcp` needs the gsc trio. The `*-mcp` backends have no public
route — the gateway proxies to them in-network and enforces OAuth Bearer; Dex is the IdP.
Removing any one breaks that URL's auth. Nothing here is redundant.

**The n8n stack is stopped since 2026-11-29** (`n8n-prod`, `n8n-db`, `waba-db`): the teeko-waba app
took over n8n's WhatsApp and TTKLIA work that day. The containers, their volumes and
`/root/stacks/n8n` with `.env.n8n` (n8n's encryption key) are all still on the host, and `n8n` is in
vps3-prod's `exclude`, so CI leaves it alone. Stop, start or look at it with the "vps3 n8n stack"
workflow (`.github/workflows/vps3-n8n.yml`); its header says why n8n is killed and never stopped
gracefully or deactivated (Meta's webhook subscription). `waba-db` is n8n's own second database
(`waba_db`, 44 MB on 2026-11-27, written by its WhatsApp flow); it is not an orphan, not the app's
database (`waba-app-db`), and it is not backed up.

The website stack moved here from vps2-prod on 2026-11-27 (database copied with
`pg_dump | pg_restore` while site-be was stopped on both hosts; all 17 tables' row counts matched).
drizzle-gateway (`pg3.teeko.ai`) can reach it in-network at `db-site:5432` once the connection
is added in its UI.

## bp-bpvps1 (`bpvps1`) — 187.127.122.41 — refreshed 2026-09-12

| Container | Image | Domain |
|---|---|---|
| traefik | traefik:v3.3 | — (no dashboard since 2027-01-02) |
| kaiteki | blueprintagency/kaiteki-main-old:latest | kaiteki.my, www.kaiteki.my |
| kaiteki-staging | blueprintagency/kaiteki-web:staging | staging.kaiteki.my |
| wordpress | wordpress:php8.2-apache | blog.kaiteki.my |
| wp-db | mariadb:11.4 | — |
| stalwart | stalwartlabs/stalwart:v0.16.21 (pinned) | mail ports 25/465/993/995/4190 (587/143/110 published, no listener); `mail.blueprintdigital.my` + `mail.kaiteki.my` via Traefik file provider |
| unbound | klutchell/unbound:latest | — (resolver for stalwart; DNSBLs need it) |
| bulwark | ghcr.io/bulwarkmail/webmail:latest | `webmail.blueprintdigital.my` + `webmail.kaiteki.my` via Traefik file provider |

**The mail platform.** One Stalwart + one Bulwark serve every domain: `kaiteki.my`,
`blueprintdigital.my`, `reservetoday.app`. `mail.blueprintdigital.my` is the canonical host
(Stalwart's default hostname, MX for every domain except kaiteki.my); `mail.kaiteki.my` is
the same box under its older name. Consolidated here from bpvps2 on 2026-09-12 (#5). Stack
README: `vps/bpvps1/stacks/stalwart/README.md`; onboarding a domain: the
`onboard-mail-domain` skill.

## bp-bpvps2 (`bpvps2`) — 187.127.207.82 — refreshed 2026-09-12

| Container | Image | Domain |
|---|---|---|
| traefik | traefik:v3.8.3 (since December 2026) | — (no dashboard) |
| traefik-socket-proxy | wollomatic/socket-proxy | — |
| booking-be-staging | blueprintagency/booking-be:staging | api.dev.reservetoday.app |
| booking-db-staging | postgres:16-alpine | — |
| booking-be-prod | blueprintagency/booking-be:latest | api.reservetoday.app |
| booking-db-prod | postgres:16-alpine | — |

No mail here. The `stalwart` / `unbound` / `bulwark` trio that served `blueprintdigital.my`
from 2026-08-06 was removed on 2026-09-12 (#12) — see "Removed 2026-09-12" below.

booking-system is a **multi-tenant** platform: one deployment serves every studio, and a
studio is a Tenant row in `tenants` — never its own stack, container or database. The two
instances here are *environments* (staging / prod), not customers.

Both come from `vps/bpvps2/stacks/booking/docker-compose.yml`, deployed twice under
`/root/stacks/booking-staging` and `/root/stacks/booking-prod`, keyed off `ENV_NAME`. The
Traefik rule reads a full `BOOKING_FQDN` from each stack's `.env`, because booking lives on
`reservetoday.app` and the host-wide `BASE_DOMAIN` is `teeko.ai`. Certificates come from the
`le-tls` resolver (TLS-ALPN-01) — see [`tls-wildcard-constraint.md`](./tls-wildcard-constraint.md)
for why DNS-01 and wildcards are not available for this zone.

Moved here from VPS3 on 2026-07-21. Deploys are driven by `deploy-be.yml` in
`Blueprint-Agency/booking-system`, not from this repo.

## Removed 2026-09-12 (#12)

| What | Where | Notes |
|---|---|---|
| stalwart, unbound, bulwark | bpvps2 | `blueprintdigital.my` mail moved to bpvps1 in #9 (A records 13:58:55Z); this copy came down at 15:21:12Z, 82 min later, after JMAP confirmed **zero** messages had arrived on it since the cutover (newest mail 2026-08-31). Its 52 MB of test mail was discarded, not migrated. |
| `stalwart_stalwart-data`, `stalwart_bulwark-{settings,admin,admin-state,telemetry}` | bpvps2 | All five named volumes removed (`compose down -v`). `stalwart_mailnet` went with them. |
| `/root/stacks/stalwart/` + `dynamic/stalwart.yml` | bpvps2 | Traefik lost its file provider, the `/certs` mount and the `mailnet` alias (recreated 15:20:54Z, ~18 s). The `acme/` tree was root-owned and had to be deleted through an `alpine` container. |
| `renew-cert.sh` daily cron | bpvps2 | `deploy`'s crontab is now empty. The zone-scoped `BPD_CF_DNS_API_TOKEN` it used went with the stack `.env`, and was **revoked in the Blueprint Cloudflare dashboard on 2026-09-15 (#20)** — it had outlived the stack it guarded by three days. |
| `stalwart_roundcube-data` | bpvps1 | 33.7 MB orphan from the Roundcube → Bulwark switch; nothing mounted it. |

**Firewall group 319466 was not touched** — it is shared with bpvps1, so closing the mail ports
here would close them on the mail host. RAM on bpvps2: 1248 → 974 MB used.

## Removed 2026-07-21

| What | Where | Notes |
|---|---|---|
| pgadmin | VPS1, VPS2 | Replaced by drizzle-gateway (now on all 3 Teeko VPS) |
| portainer (CE UI) | VPS1 | — |
| portainer_agent | VPS2, VPS3 | Port 9001 can now be closed in the Hostinger firewall |
| webapp-fe/-be/-db | VPS1 | Staging webapp retired |

**Volumes kept** (declared `external`, not deleted): `pgadmin-data` (VPS1, VPS2),
`portainer_data` (VPS1), `teeko-webapp-db` (VPS1). Purge when you're sure:

```bash
ssh bp-vps1-staging 'docker volume rm pgadmin-data portainer_data teeko-webapp-db'
ssh bp-vps2-prod    'docker volume rm pgadmin-data'
```

**DNS deleted** from Cloudflare (zone `teeko.ai`): `port`, `stagingapp`, `stagingappapi`.
`pg.teeko.ai` was **kept** and `stagingpg.teeko.ai` re-created (A → 72.61.114.7, proxied) —
drizzle-gateway took over both.
Traefik needed no changes: routes are container labels and vanished with the containers.
