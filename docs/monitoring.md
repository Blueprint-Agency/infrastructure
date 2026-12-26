# Monitoring

Host and container metrics plus container logs, shipped by one Grafana Alloy agent per host to
Grafana Cloud, with dashboards and alert rules kept in this repository (#22).

**Coverage:** the agent and the textfile probes run on **bpvps1 and bpvps2** (#23, #25) — every
host in scope. **External endpoint and TLS checks cover every public name on both** (#24).
The three Teeko hosts are **out of scope by decision** (#22): each carries
`no_monitoring: <reason>` in `vps/hosts.json`, and `check-monitoring.py` prints those reasons on
every run. Nothing on vps1-staging, vps2-prod or vps3-prod is watched.

> **Live since 2026-09-14.** Grafana Cloud stack `blueprintdigital`, region
> `prod-ap-southeast-1`. Both hosts run `alloy` and `probes` and are shipping metrics and logs;
> 15 Synthetic checks probe every public name, **each from Singapore alone** — the two booking
> `/health` checks every **2 minutes**, the other thirteen every **15** (#42, see "External
> checks"); alerts deliver to Discord. What remains _pending_ below is **testing**, not
> deployment — and the two that matter most, the Traefik stop (#24) and a real backup heartbeat
> going stale and recovering, have not been run. Deployed is not the same as proven.

> ⚠️ **The account is on a trial that ends 2026-09-27.** Limits today are Pro, not free, so any
> usage figure read before then is not the one you will live with. The `series-budget` rule
> hardcodes 8000 = 80% of the free tier's 10,000. Revisit both when the trial ends.
>
> Synthetic Monitoring's free tier **has** been sized against, on 2026-09-20: 15 checks at
> 11×3 + 4×1 probes every 60 s was **1,598,400 executions/month against an allowance of
> 100,000** — 16×, invisible only because the trial was paying for it. #42 cut it to
> **80,640/month (81%)**. `vps/shared/public-endpoints.py` prints that total on every run.

## The pieces

| | Where |
|---|---|
| Agent | `vps/<host>/stacks/monitoring/` — container `alloy`, deployed by `deploy-infra.yml` like any stack |
| Textfile probes | same stack, container `probes` — restart counts, Postgres connections, Tailscale key expiry, mail ports. `probes/bin/probe.sh` |
| Database Observability | bpvps2 only: `vps/bpvps2/stacks/db-observability/`, container `db-observability` — a second Alloy on the booking networks. See its section |
| One implementation | everything in that stack **except `docker-compose.yml` and `ci/`** is an identical copy on both hosts. CI fails if the copies drift: change both in one commit |
| Alloy version | the `FROM` line of the stack's `Dockerfile`, exact tag. CI validates `config.alloy` against it |
| What metrics ship | `metrics.allowlist` — one metric name per line, **keep** only those |
| What logs ship | `loki.process "select"` in `config.alloy` — every container, minus Traefik access logs |
| Dashboards | `grafana/dashboards/*.json` |
| Alert rules | `grafana/rules/*.yml` (Grafana file-provisioning format) |
| External checks | one Synthetic Monitoring HTTP check per public name — derived by `vps/shared/public-endpoints.py`, exceptions and the hand-typed `off_platform:` names in `grafana/synthetic/endpoints.yml` |
| Textfile seam | the `monitoring_textfile` volume, read at `/textfile` — contract in [`textfile-metrics.md`](textfile-metrics.md) |
| Applying them | `scripts/grafana-apply.py` — the files are the copy of record; UI edits are overwritten |
| Drift check | `vps/shared/check-monitoring.py`, `vps/shared/public-endpoints.py`, `scripts/test_probes_lib.sh`, in CI's `monitoring-drift` job on every push |

## Grafana Cloud entitlements

> ⚠️ **Not yet confirmed at the account.** #22 requires reading these off the account itself —
> published summaries disagree on retention. Fill this table from the Grafana Cloud portal
> (**My Account → Usage / Billing**), with the date, before trusting any figure below. The
> `series-budget` rule hardcodes 8000 = 80% of 10,000: change it with the confirmed figure.

| | Documented (#22) | Confirmed at the account |
|---|---|---|
| Active metric series | 10,000 | _pending_ |
| Logs ingested / month | 50 GB | **confirmed the hard way, 2026-10-09**: `grafanacloud_org_logs_included_usage` = 50, and when `grafanacloud_org_logs_usage` crossed it Loki set the tenant's ingestion limit to **0 bytes/sec** for the rest of the calendar month (`429 ... ingestion rate limit exceeded for user <id> (limit: 0 bytes/sec)` in every `alloy` log). The counter resets on the 1st, UTC. See "Budget" |
| Metric retention | 13 months (some summaries say 14 days) | _pending_ |
| Log retention | 30 days (some summaries say 14 days) | _pending_ |
| Users | 3 | _pending_ |
| Synthetic Monitoring executions / month | 100,000, counted per probe per run | **confirmed by usage, 2026-09-20** (#42) — the check list was read off the tenant and the bill computed from it: 1,598,400/month before, 80,640 after. The tenant's `/api/v1/tenant/limits` gives only object counts (200 checks, 22 metric labels), not the execution allowance |

## Budget

#25 asked for this measured after a week of real data. **Measured in Grafana Cloud on
2026-09-15, after one day** — not seven. Recorded anyway, because the number settles almost
immediately: active series is a function of how many containers and metric families are
collected, not of elapsed time, and at **16% of the ceiling** a further six days cannot change
the conclusion. Re-read it if a stack is added.

> ⚠️ Read on a **trial** (ends 2026-09-27), so the *limits* in force today are Pro, not free.
> The usage figures below are real; the ceiling they are measured against is the free-tier one
> the `series-budget` rule assumes, which is the right thing to plan for.

| | bpvps1 | bpvps2 | Both | Ceiling | Headroom |
|---|---|---|---|---|---|
| Series, exporters after the allowlist — **measured** | 88 (8 containers) | 66 (6 containers) | 154 | | |
| Series, estimated once deployed (+ `alloy`, `probes`, bpvps1's `backup`, and the textfile series) | ~136 | ~106 | **~242** | 10,000 | **~97.6%** |
| Synthetic Monitoring series (15 checks × 1 probe since #42, was 11 × 3 + 4 × 1) | | | _pending — read `grafanacloud_instance_active_series` after apply; #42 cuts the probe dimension from 3 to 1, so this should fall_ | | |
| Container logs, bytes in the last 24 h — **measured** | 2.0 MB (wordpress 1.6 MB, stalwart 0.36 MB) | 7 KB | ~2 MB/day ≈ **60 MB/month** | 50 GB | **~99.9%** |
| Database Observability **logs** (#166), measured 2026-10-09, the 24 h before the cut-off | | **6.17 GB** (`op="query_association"`, from `query_details` — first blamed on `query_samples`, wrongly; #54); every other stream on both hosts < 0.1 GB | **188 GB/month** | 50 GB | **−276%** — the whole allowance by the 9th |
| **Measured in Grafana Cloud, 2026-09-15** (1 day, see above) | 154 | 128 | **1,569 total**, incl. Synthetics and Grafana's own series | 10,000 | **84.3%** |
| Database Observability (#166), **estimated** — see its section | | ~1,100 | ~1,100 | | _re-read after deploy_ |

> ⚠️ **Logs are a budget too, and this table only ever counted container stdout.** On
> 2026-10-09 the `db-observability` stack's `query_details` collector (blamed on `query_samples`
> at the time, wrongly — so the same stream had 80% of November by the 11th, #54), which is Loki lines and
> not series, had shipped 6 GB a day since the counter reset on Oct 1 and used the month's 50 GB
> by 12:11. Loki then refused **every** log push from both hosts — and from Grafana's own
> Synthetic Monitoring probe, which writes each check's log to the same tenant. The probe
> choked on the 429s and reported a `probe_success` sample about every 16 minutes instead of
> every 2, so `endpoint-down-2m` saw an empty window at most evaluations and `DatasourceNoData`
> flapped 43 times in a day while every site was up. Grafana's status page said nothing,
> correctly: nothing of theirs was broken. The collector is off (its `config.alloy` says why);
> the `DatasourceNoData` silence on the two `endpoint-down-*` rules was set to expire
> 2026-11-01 10:00 KL, after the reset. **A new log stream gets a measured bytes/day here
> before it ships**, the same as a new metric family gets a series count. To read the state
> of the inbox: Explore → `grafanacloud-usage` → `grafanacloud_org_logs_usage` (GB so far this
> month) and `grafanacloud_logs_instance_discarded_bytes_per_second{reason="rate_limited"}`.
> Both are now alerts (infra#40, `grafana/rules/ingestion.yml`): `logs-quota-budget` warns at 80%
> of the month's allowance and `logs-dropped` fires while Loki is refusing pushes. They read
> `grafanacloud-usage`, which Grafana writes about the account, so they keep working when the
> agents are refused. They were applied on 2026-10-25, with the month already spent, so both
> fire until the 1st resets the counter.

**The second time, and what closed it (#54, 2026-11-11).** The October fix turned off the wrong
collector, so the same stream had used 40 of November's 50 GB by the 11th — 4.1 GB a day, two
days from the cut-off. What is in place now, each of them independent of the others:

| Guard | Where | What it does |
|---|---|---|
| Trim | `db-observability/config.alloy`, `loki.process "trim"` | cuts `querytext` to 1,000 characters; drops any line still over 8 KB; at most 3 lines/s per instance |
| Slower collectors | same file | `query_details` every 5 min, `schema_details` every 10 min (defaults: 1 min) |
| Container logs | `monitoring/config.alloy`, end of `loki.process "select"` | drops lines over 8 KB; at most 2 lines/s per container, burst 600 |
| Forecast alert | `logs-pace` | fires when the last 24 h's growth, repeated to month end, passes 100% |
| CI | `scripts/test_log_pipeline.sh` | runs the real trim in the pinned Alloy image; a pattern that stops matching fails the build |

Measured after the fix, 2026-11-11, per day for both instances together:

| Stream | Before | After |
|---|---|---|
| `op="query_association"` (query text) | 4.13 GB | ~31 MB |
| `op="table_detection"` (schema, every 10 min) | ~20 MB | ~2 MB |
| `op="create_statement"` (schema) | ~20 MB | ~20 MB — it arrives as one ~200 KB burst per instance about every half hour, on the collector's own cache cycle, and does **not** follow `collect_interval` |
| `op="query_parsed_table_name"` | ~11 MB | ~11 MB |
| Container logs, bpvps1 / bpvps2 | 1.7 MB / 0.6 MB | unchanged |
| **Everything** | **~4.2 GB/day** | **~0.07 GB/day ≈ 2 GB/month, 4% of the allowance** |

These are a clean 30-minute window after the deploy, times 48, plus the half-hourly burst — not
a full day. **Re-read after 24 hours** with
`sum by (op) (bytes_over_time({service_name="integrations/db-o11y"}[1d]))` and correct the table.

Agent cost of the trim, measured on bpvps2 with it live: `db-observability` 0.5% CPU, 62 MiB.
Known cost of the slower collectors: a Grafana time range under 5 minutes may show a query
without its text, and under 10 minutes no schema.

> **Testing a log pipeline on a monitored host ships the test.** The audit's own prototype ran
> the trim in a throwaway container on bpvps2 and `alloy` shipped its ~190 KB of output to Loki
> like any other container's. Run such containers with `--log-driver none`, as
> `scripts/test_log_pipeline.sh` does.

The estimate above was ~242 for the two hosts; the hosts themselves came in at **282**, close
enough. The rest of the 1,569 is Synthetic Monitoring and Grafana Cloud's own bookkeeping
series, which the estimate did not attempt. `Active series over 80% of the ceiling` is
`inactive`, with room for roughly five more hosts before it is not.

How the source figures were taken: series — the real exporter config run briefly on each host
and its output filtered through `metrics.allowlist` (root cgroup dropped, as `config.alloy` does);
logs — `docker logs --since 24h <c> | wc -c` for every running container.

Per container, expect ~7 series (more if it sits on several networks), plus 1 restart-count
series. Per backup target 2, per Postgres 2, per mail port 1.

**After a week** (the acceptance figure): Explore → `grafanacloud-usage` →
`grafanacloud_instance_active_series` and `grafanacloud_logs_instance_bytes_received_per_second`
(× 86400 for a day). Record both here with the date and the headroom against the **confirmed**
ceiling.

> **First deploy replays old logs once.** With no saved read positions, Alloy's Docker log
> source reads each container's whole log. On bpvps1 on 2026-09-14 that was ~42,000 WordPress
> lines in the first minute (seven weeks of Apache access log). One-time, a few tens of MB; Loki
> may refuse the oldest lines as too old, which Alloy logs as warnings for a few minutes.
> `monitoring_alloy_data` keeps positions afterwards — do not delete it casually.

**Agent overhead**, smoke runs with the real config: bpvps2 (1 vCPU / 4 GB) ~69 MiB, ~1% CPU
(2026-09-13); bpvps1 (2 vCPU / 8 GB) ~68 MiB, <1% CPU (2026-09-14). Caps: 0.5 CPU / 384 MiB for
`alloy`, 0.1 CPU / 64 MiB for `probes`. _Re-measure after a week of real shipping._

## Labels

Every metric and log line carries:

| Label | Value |
|---|---|
| `host` | `MONITORING_HOST` in the stack's compose — the `vps/hosts.json` key, `bpvps1`/`bpvps2`. Not the kernel hostname; CI checks it matches the key the rules use |
| `container` | `booking-be-staging`, `stalwart`, `traefik`, … |
| `compose_project` | the **stack directory** on the host — `booking-staging` vs `booking-prod` |
| `compose_service` | the compose service key — `booking-be`, `db-booking`, … |

One more, **on logs only, and only on `booking-be`**: `level`, the Pino level of each JSON line
(`trace` … `fatal`). The backend's other fields — `requestId`, `tenantId`, `actorId`, `job`,
`webhook`, `outcome` — are **never labels**: the first three are unbounded (a stream per request,
Tenant or user), and all six are read at query time with `| json`. A Tenant is always its id,
never a studio's name, in every query and rule.

```logql
sum by (container) (count_over_time({container="booking-be-staging", level="error"} [5m]))
{container="booking-be-staging", level="error"} | json | webhook="stripe"
sum(count_over_time({container="booking-be-staging"} |= "cron job ok" | json | job="<job>" [25h]))
```

> ⚠️ **Never count `outcome="ok"` on its own.** The backend's outbound-call wrapper
> (`be/src/lib/outbound.ts`) logs `outcome: "ok"` for every Stripe, storage and email call too —
> and inside a cron run those lines carry that run's `job`, so a count of `job=<name>` plus
> `outcome=ok` counts calls, not runs. The heartbeat is the *message*: `cron job ok`, written
> once per run by `be/src/jobs/index.ts`. `grafana/rules/booking.yml` matches on it.

Probe heartbeats carry `probe` (`docker`, `postgres`, `mail`, `tailscale`) — **never `job`**, which
the agent's scrape owns and would rename to `exported_job`.

> **booking-staging and booking-prod are one compose file deployed twice.** Their service keys
> are identical; only `container` and `compose_project` tell them apart. Filter on one of those,
> never on `compose_service` alone — `booking-staging` is the instance with the real data.

## Metrics: the allowlist

Only names in `metrics.allowlist` leave the host. A metric family costs nothing until it is
listed. **Adding a metric is a line in the allowlist plus the panel or rule that reads it**, in
the same commit. CI fails:

- an allowlisted name that no panel or rule under `grafana/` reads — budget spent on nothing;
- a `node_*` / `container_*` / textfile-producer name a panel or rule reads that is not
  allowlisted — the agent drops it, so the panel is empty or the rule never fires;
- any allowlist line that is not a bare metric name. Alloy joins the lines with `|` into one
  regex; a comment or a `(` would silently change it.

Collected on both hosts: host CPU, memory, disk and network (`node_*`); per-container CPU, memory,
disk I/O and network plus `container_last_seen` (`container_*`, cadvisor built into Alloy); and
the textfile producers' metrics. Container **disk** is I/O bytes, not usage: cadvisor's usage
figure walks each container's filesystem, which is not a cost to put on a 1 vCPU host.

## Logs: what is shipped

Every container's stdout/stderr, labelled as above, **except Traefik access logs**.

> **Decision (#23): Traefik access logs are excluded, not sampled.** A busy proxy's access log
> can spend the whole monthly log allowance, and neither Traefik incident in this repo's history
> was diagnosed from it — the 13-minute `Host()` outage and the ten-week VPS1 404 were both in
> Traefik's own error/router log, which is kept. Neither host's Traefik enables `--accesslog`
> today; the drop rule matches both the common-log and JSON formats, so turning it on later does
> not quietly become the biggest line on the bill. WordPress's own Apache access log on bpvps1
> **is** shipped — 1.6 MB/day, measured.

**bpvps1's root-owned stacks are read like any other.** The agent reads logs through the Docker
socket, not the stack directories, so `root:root` on stalwart/traefik/wordpress does not matter.
Confirmed on the host on 2026-09-14 rather than assumed: every container's log driver is
`json-file`, and a smoke run's log tailer attached to all eight containers with no error.

> **No root step was needed to create bpvps1's stack dir.** #25 expected one; on 2026-09-14
> `/root/stacks` on bpvps1 is `deploy:deploy`, so CI's `mkdir -p /root/stacks/monitoring` creates
> it `deploy`-owned on the first deploy. `ci/post-sync.sh` refuses the deploy if anything in it is
> ever not `deploy`-owned. If `/root/stacks` is ever re-owned by root, the fix is once, as root:
> `install -d -o deploy -g deploy /root/stacks/monitoring`.

Search in Grafana Cloud → **Explore → grafanacloud-logs**:

```logql
{host="bpvps1", container="stalwart"} |= "some text"
```

**Log caps on the host (#166).** Every service in the booking compose carries `logging:` json-file,
`max-size: 10m`, `max-file: 3` — at most 30 MB of local log per container, whatever a crash-loop
writes. Loki is the durable copy; rotation only drops the host-local tail. The booking compose is an
`app_stack`, so the caps take effect when booking-system's deploy next recreates the containers
(or `docker compose up -d` by hand in `/root/stacks/booking-{staging,prod}`). Check with
`docker inspect booking-be-staging --format '{{json .HostConfig.LogConfig}}'`.
Since #54 the same cap is on `alloy` and `probes` on both hosts and on bpvps2's `traefik` and
`backup` — before it, bpvps2's had no cap at all, and an agent logging one `429` per push for
three weeks was free to fill the disk. (bpvps1's Docker daemon already defaulted to it.)

**What is NOT shipped: too long, or too many (#54).** After the Traefik and `level` stages,
`loki.process "select"` drops any line over 8 KB and limits each container to 2 lines a second
with 600 saved up for a burst. Ordinary volume is ~2 MB a day for both hosts, so neither is near
anything real; they exist so one container in an error loop cannot spend the shared 50 GB.
Dropped lines are counted on the agent's own metrics, which are not shipped:
`ssh bp-<host> 'curl -s 127.0.0.1:12345/metrics | grep -i dropped'`. A counter appears there
only once something has been dropped.

## Database Observability (#166)

Grafana Cloud's **Database Observability** — query statistics, query samples with wait events, and
schema details — for **both booking Postgres instances**, from its own stack on bpvps2:
`vps/bpvps2/stacks/db-observability/`, container `db-observability`.

| | |
|---|---|
| Why a separate stack | the `alloy` agent is on the host network and neither Postgres publishes a port; this one joins `booking-staging-network` and `booking-prod-network` and dials `booking-db-staging` / `booking-db-prod`. And the monitoring stack is one implementation on both hosts; only bpvps2 has these databases |
| Postgres side | the booking compose's `command:` preloads `pg_stat_statements` with `compute_query_id=on`, `pg_stat_statements.track=all`, `track_activity_query_size=4096` — startup settings, so the next booking deploy restarts each Postgres once |
| Monitoring role | `db-o11y`, `pg_monitor` only, `NOBYPASSRLS`, connection limit 10, a different password per instance (hygiene — blast radius and independent rotation; no Grafana or Postgres document requires it). **It cannot read a row of booking data** — no `SELECT`, no `pg_read_all_data`. Created by hand once per instance with `setup-db-o11y.sql` (below) |
| Collectors | `query_details`, `schema_details`, and the exporter's `stat_statements`, `database`, `stat_database`. **`query_details` runs every 5 minutes and its query text is cut to 1000 characters** (#54): at the defaults it shipped ~4–6 GB of Loki lines a day — ten bulk `INSERT`s of ~150 KB each, re-sent every minute — and spent the free tier's month of logs in nine days (see "Budget"). **`query_samples` is off since 2026-10-09**: it was blamed for that stream, wrongly, and stays off because its own volume has never been measured — the "query samples" view is the casualty. **`explain_plans` is off**: `EXPLAIN` needs `SELECT` on every table it plans. Grafana's alternative grant `pg_read_all_data` does **not** set `BYPASSRLS`, and booking-system's migration `0033` `FORCE`s row-level security on every `tenant_id` table — so it would read those back *empty*. What it would expose is what `0033` leaves outside RLS: the `tenants` / `tenant_settings` rows (each Tenant's identity, premises and branding copy) and any table with no `tenant_id`. That is the reason to refuse it |
| Object grants skipped | Grafana's setup page also asks for `GRANT SELECT ON ALL TABLES` (or `pg_read_all_data`) "for detailed data". Skipped, and the schema tab still fills — but **only because Alloy v1.19.2's `schema_details` reads `pg_catalog`, never `information_schema`**. This is version-coupled: re-read that collector before the stack's `Dockerfile` tag moves |
| Labels | `job="integrations/db-o11y"` (what Database Observability looks for), `instance` = `booking-staging` / `booking-prod`, `host` |
| Budget | **Three budgets, not one.** Series: a keep-list in its `config.alloy` (`prometheus.relabel "keep"`); ~290 per instance measured against a local Postgres, `stat_statements { limit = 100 }` bounds it near 540 each, **~1,100 for both**. Logs: `query_details` and `schema_details` write Loki lines, ~65 MB a day after the trim (see "Budget" — untrimmed it was 4–6 GB a day). **Host-hours**: the product itself is metered at 2,232 a month included, which is **three instances**; two use 48 a day, ~64%. `dbo11y-hours-pace` alerts if a month is on pace to pass it |
| Not collected | Postgres's own server log (the `logs` collector wants `log_line_prefix` changed and a file to tail; its container log already reaches Loki through `alloy`) |

### Turning it on — once, in this order

1. **Two passwords, before merging**, hex so they need no URL escaping: `openssl rand -hex 24`,
   twice. Store them as **secrets** `DB_O11Y_STAGING_PASSWORD` and `DB_O11Y_PROD_PASSWORD` in the
   **bpvps2** GitHub Environment on `Blueprint-Agency/infrastructure`. An unset one fails the deploy
   by design — and the merge deploys this stack.
2. **Merge.** CI deploys `db-observability` (it logs `failed to ping database` and retries until
   step 4 — expected), redeploys `alloy` on both hosts, and syncs the booking compose without
   starting it (booking is an `app_stack`).
3. **Restart each booking Postgres onto the new settings**: booking-system's next deploy does it, or
   `docker compose up -d` in each `/root/stacks/booking-*` — a few seconds of database downtime
   each; it also applies the log caps. Confirm:
   `docker exec booking-db-staging sh -c 'psql -U "$POSTGRES_USER" -d postgres -tAc "show shared_preload_libraries"'`
   prints `pg_stat_statements`.
4. **Create the role** on each instance, from `/root/stacks/db-observability` on bpvps2, where CI put
   the SQL. The script refuses to run before step 3:
   ```bash
   read -rs PW   # the staging password from step 1
   docker exec -i -e PW="$PW" booking-db-staging sh -c \
     'psql -X -v ON_ERROR_STOP=1 -U "$POSTGRES_USER" -d postgres -v pw="$PW" -v booking_db="$POSTGRES_DB"' \
     < setup-db-o11y.sql
   # then the same with the prod password and booking-db-prod
   ```
   Pass: all four privilege columns `t` — `has_pg_monitor`, `has_pg_read_all_stats`,
   `password_is_scram`, `no_redacted_query_text` — plus `compute_query_id = on`,
   `pg_stat_statements_track = all`, `track_activity_query_size = 4096`. (The old check,
   `count(*) > 0 FROM pg_stat_statements`, proved nothing: the extension grants that view to
   `PUBLIC`, so it passed even when `GRANT pg_monitor` had not taken.)
5. **Verify**: `ssh bp-bpvps2 'docker logs --tail 50 db-observability'` shows no `failed to ping
   database`; Grafana Cloud → **Database Observability → Configuration → Telemetry status** passes
   for `booking-staging` and `booking-prod`; **Queries overview** lists queries within a few minutes.

   Also check the connection limit, which is a guess and not a measurement:
   ```bash
   ssh bp-bpvps2 "docker logs db-observability 2>&1 | grep -i 'too many connections'"
   ```
   `CONNECTION LIMIT 10` on the role is unvalidated: the exporter's autodiscovery scrapes every
   database, and `schema_details` opens a **separate connection per discovered database**, on top
   of the component's own pool. With two databases (`postgres` and the booking one) 10 should
   hold. If that grep matches, raise it —
   `ALTER ROLE "db-o11y" CONNECTION LIMIT 20;` on that instance — and say so here.

If a Database Observability view stays empty while telemetry status passes, the keep-list is the
first suspect: it names what leaves the host, and a newer Database Observability may read a metric
it does not keep.

## External checks

The ten-week VPS1 outage had every container healthy and every domain answering 404. Nothing on
the host can see that. **Grafana's own probes, outside our network, request every public name** —
from **Singapore** (`probes:` in `grafana/synthetic/endpoints.yml`), the two booking `/health`
names every **2 minutes** and the other thirteen every **15**. Why those numbers, and what they
cost in detection time, is "Cadence and the free-tier budget" below.

**The list of names is derived, never typed.** `vps/shared/public-endpoints.py` reads every
Traefik router on bpvps1 and bpvps2 — compose labels, fanout per destination, and the file
provider's `dynamic/*.yml` — and checks it against `apps/registry.yml`. A new router is a new check
with no other edit. CI fails when:

- a registry domain on bpvps1/bpvps2 is served by **no router** on that host (registry drift — how
  `bookingapi.teeko.ai` sat in the registry until 2026-08-31);
- a router's `${VAR}` has no value under `vars:` in `endpoints.yml`. Those values live in host
  `.env` files; read them with `docker inspect <container>` and its `traefik.*.rule` label;
- a registry domain is `skip`ped, a skip has no reason, or an entry names no router;
- an `off_platform:` entry (below) has no reason or no platform, names a platform that is a VPS
  host key, appears under `endpoints:` as well, or names something a router here *does* serve;
- an entry in either block carries a key the file does not know (a typo'd `frequncy:` is a check
  running at a cadence nobody chose), or a `frequency` that does not parse or is under 10 s.

```bash
python vps/shared/public-endpoints.py        # the names, the host each is on, the URL probed
```

Each check: `GET https://<name>/` — or the `path:` an entry under `endpoints:` names instead —
redirects followed, **fail on plain HTTP**, 10 s timeout, labels `host`, `cadence` and
`managed_by=infrastructure`. The job name is the hostname. `grafana-apply.py`
creates, updates, and deletes a managed check whose router is gone; a hand-made check is never
touched.

**Skipped:** `traefik-bpvps1.teeko.ai` and `traefik-bpvps2.teeko.ai` — the dashboard routers exist
but neither name has a DNS record (2026-09-14), so nothing outside can reach them.

**Probed somewhere other than `/`:** `api.dev.reservetoday.app` and `api.reservetoday.app` are
probed at **`/health`**. `/` answers 200 from Hono without touching Postgres, so a backend whose
database was gone probed as healthy; `/health` runs `SELECT 1` and answers 503 when it is not
(booking-system#166). This is what makes `endpoint-down-2m` the "API down" alert for booking — see
"Alerts" above for why there is no second, booking-labelled copy of that rule.

### Names we do not host: `off_platform:` (#37)

booking-system's two frontends are Next.js apps on **Vercel**, so no Traefik router here mentions
them and nothing can derive them. They are the one thing typed by hand, in a block of their own so
the derived list stays the source of truth for everything self-hosted. Each entry carries a
mandatory `reason` and a mandatory `platform` (which becomes the check's `host` label), and may
override `path`, `probes` and `frequency`. Since #42 all four take the file-wide defaults —
Singapore, every 15 minutes — so none of them overrides anything but `path`.

| Name | Serves | Probed at | Why this URL |
|---|---|---|---|
| `www.reservetoday.app` | fe-client, production | `/` | `www` is a reserved non-Tenant label, so it names no studio |
| `www.dev.reservetoday.app` | fe-client, staging | `/` | same; the bare `dev.reservetoday.app` has **no DNS record** |
| `admin.portal.reservetoday.app` | fe-portal, production | `/platform` | the super portal — `admin` is a label the app recognises, not a studio |
| `admin.portal.dev.reservetoday.app` | fe-portal, staging | `/platform` | same |

**No check URL may contain a studio slug.** fe-client is served at `{slug}.reservetoday.app`, and
booking-system's `CLAUDE.md` forbids a real studio's name in any file. It does not have to: `www`,
`staging`, `app` and `admin` are reserved labels that no Tenant can ever hold, so these four URLs
are permanently slug-free. `/` on the portal answers 307 → `/platform`; `/platform` is probed
directly, so the check asserts the page renders rather than that a redirect exists.

> ⚠️ **What a green frontend check does not mean.** The client's no-Tenant page asks the API for
> nothing — by design: a hostname naming no Tenant carries no Tenant context, so it may serve only
> pages that need none. So `www…` green means *Vercel is serving the deployment*, not *a studio's
> booking page works*. Tenant resolution, the API and the database are what the `api.*` `/health`
> checks cover. Closing that gap needs a slug-free route on fe-client that exercises one real
> Tenant lookup without naming it — a booking-system ticket, not this repository.

### Cadence and the free-tier budget (#42)

Grafana Cloud free allows **100,000 Synthetic Monitoring executions a month, counted per probe
per run**. A 30-day month is 43,200 minutes, so the entire allowance is about **2.3 executions a
minute** across every check. One name, one probe, every 60 s is 43,200 — 43% of it.

**Read at the account on 2026-09-20** (`GET /api/v1/check/list` on the Synthetic Monitoring API,
the tenant's own record of what it runs): 15 checks, 11 of them from 3 probes and 4 from 1, every
one at 60 s.

| | Before | After |
|---|---|---|
| `api.dev` + `api` (`/health`) | 2 × 3 × 43,200 = 259,200 | **2 × 1 × 21,600 = 43,200** (every 2 min) |
| Everything else | 9 × 3 × 43,200 + 4 × 1 × 43,200 = 1,339,200 | **13 × 1 × 2,880 = 37,440** (every 15 min) |
| **Total / month** | **1,598,400** — 16× the allowance | **80,640** — 81%, ~19,360 spare |

That is about **six more names at 15 minutes** before the free tier is gone.
`python vps/shared/public-endpoints.py` prints this total on every run, so the price of adding a
check is visible at the moment it is added.

**What it costs, honestly:**

- **One probe, not three.** "Fires only when every probe fails, so one probe's own network
  trouble is not a page" was the premise `grafana/rules/endpoints.yml` was written on, and it is
  no longer true. With a single probe a flaky hop out of Singapore is indistinguishable from an
  outage. What survives is the window — two consecutive failures, never one.
- **Detection is slower.** The #24 test measured a phone alert 2 min 37 s after Traefik stopped.
  At a 2-minute cadence that becomes roughly **6–7 minutes** for the booking APIs, and up to
  **~31 minutes** for everything else. Fifteen minutes of a dead webmail page will go unnoticed.
  That is the trade being bought.
- **Paying for Synthetic Monitoring is the other real option** if the slower cadence hurts. It
  should be a decision, not something arrived at by forgetting a trial's end date.

**⚠️ The window has to grow with the interval, and this is the part that breaks quietly.**
`max_over_time(probe_success[2m])` over a series that only updates every 15 minutes is empty at
most evaluations — the alert would flicker on staleness instead of firing on failure. So:

- one `endpoint-down` rule **per cadence** — `endpoint-down-2m`, `endpoint-down-15m` — each with
  a window of **2 × interval + 1 min** of Synthetic Monitoring push lag (5 m and 31 m);
- every check carries its cadence as a `cadence` label, and each rule matches on it, so a check
  is covered by exactly one rule;
- `sm_check_info` is pushed per run too, so the joins read `last_over_time(sm_check_info[window])`
  rather than the bare selector, which would be stale for Prometheus's 5-minute instant lookback.
  Same for `probe_ssl_earliest_cert_expiry` in `tls-expiry` and in the dashboard.

`scripts/test_grafana_apply.py` fails the build if a cadence in use has no rule, if a rule covers
a cadence nothing uses, if a window is not `2 × interval + 1m`, if a join reads `sm_check_info`
instantly, if the Endpoints dashboard's own windows are narrower than the slowest cadence, or if
a rule's `relativeTimeRange` is shorter than its own window. **Adding a third cadence means
adding a rule**, and CI will say so.

**Synthetic Monitoring accepts 30 s to 1 h** for an HTTP check — measured against the account on
2026-09-20, not read off a docs page. `public-endpoints.py` enforces that range, so a
`frequency: 2h` fails in CI rather than mid-apply. To check any check setting cheaply without
writing anything, `POST <GRAFANA_SM_URL>/api/v1/check/validate` with a check body answers
`{"valid": true|false, "findings": […]}`.

> **A gap in the results is not an outage (#54).** Both `endpoint-down-*` rules keep their last
> state when the query returns nothing (`noDataState: KeepLast`). They used to say NoData, and
> while Loki was refusing logs in October 2026 — the probe lost samples with them —
> `endpoint-down-2m` flipped into NoData **1,178 times in eleven days**, each one a message that
> read as a site being down. Silence is now one rule's job: `probe-results-stale` fires once, as
> a warning, when no check has reported for half an hour. So the first apply after a cadence
> change no longer pages: for up to fifteen minutes the rule for the new cadence matches
> nothing, and says nothing.
>
> ⚠️ **The cost of KeepLast: an alert can outlive its check.** If a name is firing and you then
> move *every* check off that cadence (or Synthetic Monitoring stops altogether), the rule's
> query returns nothing and the alert stays firing, repeated every 4 hours, for a site that may
> be fine. Clear it by deleting that rule from `grafana/rules/endpoints.yml` (the test will
> demand it anyway when a cadence has no checks) and applying. And a site that goes down *during*
> a gap is not seen until results return; `probe-results-stale` is what tells you there is a gap.

**Who renews each certificate** — where to look when `tls-expiry` fires:

| Names | Certificate from |
|---|---|
| `mail.`/`webmail.` `kaiteki.my` and `blueprintdigital.my` | `vps/bpvps1/stacks/stalwart/renew-cert.sh` (acme.sh, DNS-01) |
| `webmail.reservetoday.app` | bpvps1 Traefik, `le-tls` (TLS-ALPN-01) — the record must stay DNS-only on Vercel |
| `api.reservetoday.app`, `api.dev.reservetoday.app` | bpvps2 Traefik, `le-tls` (TLS-ALPN-01) — [`tls-wildcard-constraint.md`](tls-wildcard-constraint.md) |
| the four `off_platform:` frontend names | **Vercel**, automatically, for the `*.reservetoday.app` / `*.portal[.dev].reservetoday.app` wildcards. Nothing here renews them; `tls-expiry` on one of these is a Vercel problem, not an `acme.sh` one |

## Mail ports: probed from bpvps2

HTTPS checks cannot see SMTP or IMAP, so bpvps1's mail ports **25, 465 and 993** are probed by the
`probes` container on **bpvps2** (`MAIL_PROBE_TARGET` in bpvps2's monitoring compose), every minute,
as `mail.blueprintdigital.my`.

- **Never from bpvps1 itself** — a probe from the mail host never leaves the box. **Never from a
  laptop** — home ISPs block outbound 25, so it reads BLOCKED on a healthy server. With the Teeko
  hosts out of scope, bpvps2 is the only prober left.
- **Addresses, not names.** `probe.sh` resolves the target and refuses to probe when any of its
  addresses is one of this host's own. Proven on 2026-09-14: pointed at `mail.blueprintdigital.my`
  on bpvps1, it refused with "this host IS mail.blueprintdigital.my (187.127.122.41)".
- **Polite, so bpvps2 never gets banned.** It waits for the greeting (`220` / `* OK`), then sends
  one `QUIT` / `a LOGOUT`. It never talks first (an SMTP "early talker" is a spam signal) and never
  hangs up silently (loitering). 465 and 993 are full TLS handshakes. If `mail-port-down` ever
  fires for every port while mail works for users, check for a Stalwart ban on 187.127.207.82 and
  add it as an `x:AllowedIp` entry (`vps/bpvps1/stacks/stalwart/README.md`).
- **Two in a row** is counted by the prober itself, so it does not depend on scrape timing. #29's
  nightly mail-store snapshot stops Stalwart at 04:30 — 4 s measured, so one failure at most. Its
  worst case (~13 min, `docs/backup-restore.md`) **does** fire this and `container-down-bpvps1`,
  and should: mail is down. Check `docker logs backup` first.

## Alerts

The policy is deliberately short: a handful of rules, each meaning one thing a person must act on.

| Rule | Severity | Fires when |
|---|---|---|
| `container-down-<host>` | critical | a declared container has reported no metrics for 3 min, held 1 min — **and the host's own metrics are arriving** (#54): a dead agent or host is `metrics-stale-<host>`, once, not one message per container |
| `container-restarting` | critical | a container restarted 3 or more times in 15 min (Docker's restart policy) |
| `disk-warning` / `disk-critical` | warning / critical | a real disk at 80–95% / over 90%, held 5 min. Past 95% only the critical speaks; from 90 to 95 both do, on purpose — ranges that met exactly at 90 left a disk hovering there with no alert at all |
| `memory-high` | warning | memory over 90%, held 15 min |
| `postgres-connections` | warning | a Postgres over 80% of `max_connections`, held 5 min |
| `mail-port-down` | critical | bpvps1's port 25, 465 or 993 failed two probes in a row from bpvps2 |
| `endpoint-down-2m` / `endpoint-down-15m` | critical | the probe failed a public name two runs in a row — one rule per cadence, because the window has to be 2 × the interval + 1 min (#42). The `15m` rule also holds 2 min. Missing results keep the last state; they never alert here |
| `probe-results-stale` | warning | no check at all has reported in 15 min, held 15 min: Synthetic Monitoring is blind. The one alert for missing probe data (#54) |
| `tls-expiry` / `tls-expiry-critical` | warning / critical | a served certificate has 7–20 whole days left / under 7, held 10 min |
| `backup-stale-<host>` / `backup-critical-<host>` | warning / critical | a backup target's last success is 26–50 h old (one night missed) / over 50 h (two). No heartbeat at all: warning after 15 min, critical after 50 h |
| `tailscale-key-expiry` | warning | a node's `Self.KeyExpiry` is present |
| `probes-stale-<host>` | warning | a textfile probe has not completed within its own max age, or no probe heartbeat at all |
| `textfile-unreadable` | warning | a `*.prom` file cannot be parsed, held 5 min |
| `series-budget` | warning | active series > 80% of the ceiling, held 1 h |
| `logs-quota-budget` | warning | this month's logs ingested > 80% of the plan's included GB, held 15 min — or the usage figure cannot be read (infra#40) |
| `logs-pace` | warning | the last 24 h's log growth, repeated to the end of the month, passes 100% of the allowance, held 30 min. The early warning: day one of a bleed, not two days before the cut-off (#54) |
| `logs-dropped` | warning | Loki refused logs for rate limiting at any point in the last 15 min — they are being thrown away now (infra#40). A warning since #54: with the allowance spent nothing can be done until the 1st, so silence it until then |
| `sm-executions-pace` | warning | Synthetic Monitoring executions on pace to pass 90% of the month's 100,000, held 1 h. At 100% every check stops (#54) |
| `dbo11y-hours-pace` | warning | Database Observability host-hours on pace to pass the month's included 2,232 (three instances), held 1 h (#54) |
| `metrics-stale-<host>` | critical | not one sample from that host's agent has reached Grafana Cloud in 3 min, held 2 min: about **5–6 min after it stops shipping** (was ~10 until #54 — it is now the only page for a dead host, so it cannot be the slow one). While it fires, `container-down-`, `probes-stale-` and `backup-*-<host>` stay quiet and those things are **unwatched**. A revoked or expired token, a dead agent, a dead host (infra#40) |
| `metrics-received-zero` | critical | the account's metrics instance received no samples at all for 5 min, held 5 min. Grafana's side or the account; a backstop, **not** the token alarm (infra#40) |
| `textfile-canary-stale` | info | only during the seam test |

And booking-system's own, every one of them labelled `app: booking` so it lands in the booking
channel (`grafana/rules/booking.yml`, from booking-system#166):

| Rule | Severity | Fires when |
|---|---|---|
| `booking-error-rate` | warning | more than 20 `level=error` or `fatal` lines from a `booking-be` instance in 5 min, held 2 min |
| `booking-stripe-webhook-failed` | critical | **any** `level=error` line with `webhook=stripe` in 5 min |
| `booking-stripe-call-failed` | warning | **any** call from the backend to Stripe that errored or timed out in 5 min, except the expected refusals listed in the rule |
| `bk-job-<job>-<stg\|prd>` | warning | no `cron job ok` line for that job in 2 h, held 15 min, **and the month's logs allowance is not spent** (usage under 98% of it) — four rules, two jobs × staging and prod |

**"API down" is not in that table**, and that is deliberate: `endpoint-down-2m` above already fires
when the probe has failed `api.dev.reservetoday.app` or `api.reservetoday.app` twice in a row,
which is what booking-system#166 asked for. It is an infra rule with no `app` label, so **a
booking API outage arrives in the infra channel, not the booking one** — known, and the reason a
duplicate booking-labelled copy was not added is that one outage would then send two messages
with two thresholds to keep in step. What *was* added is the probe path: both names are now
probed at `/health` (`grafana/synthetic/endpoints.yml`), which runs `SELECT 1`, so an instance
whose Postgres is gone fails the check instead of answering 200 from `/`.

**Why the booking rules are not per host, but the job ones name their container.** Same split as
below: `booking-error-rate` and `booking-stripe-webhook-failed` count a value that is PRESENT, so
one rule covers both instances and `sum by (host, container)` names the one that is wrong.
A job heartbeat that stops produces **no Loki series at all**, and a `sum by (…)` over nothing
yields nothing — so each job rule names its container and its job literally, turns "no lines" into
`0` with `or vector(0)`, and sets `noDataState: Alerting` so that silence from Loki itself is also
read as failure rather than as health. There is no `env` label anywhere: the agent does not set
one, and `container` (`booking-be-staging` / `booking-be-prod`) is how every other rule in this
repo tells the two instances apart.

**Why some rules are per host.** A rule that fires on a value that is present and too high
(disk, memory, restarts) is written once for every host. A rule that must notice **silence** —
a container gone, a heartbeat gone — has to name the host in its selector, so
`container-down-`, `backup-stale-`, `probes-stale-` and `metrics-stale-` exist once per host. CI
requires them for every monitored host, and every selector in them must carry that host's `host=`
matcher.

**How a rule's annotations are written.** `summary` names *what* is checked and nothing about
its state (`Disk / on bpvps2`); `value` says what is wrong (`93% full`); **`action` is the first
thing to do, in 120 characters or fewer**, and is what Discord prints as "Do:" (#54);
`description` is two lines of why it matters, shown in Grafana, and this runbook holds the
rest. CI fails a rule missing any of the first three, or with a long `action`. Grafana
re-renders annotations at the moment an alert resolves, so a summary written as "X is broken"
arrives in Discord under ✅ RESOLVED still saying it is broken. The Discord template in
`grafana/alerting/notifications.yml` prints `value` only under **Firing**.
Why, with sources: `docs/research/grafana-discord-alert-format.md`.

**How a message reads (#54).** One message is one host's incident at one severity:

```
🔴 CRITICAL · bpvps2 · 3 firing
Firing
• traefik on bpvps2: no metrics for 3 minutes · since 11 Nov 14:02
> Do: `ssh bp-bpvps2 'docker ps -a'`, then `docker logs --tail 50 <name>` for the one that is gone
• backup on bpvps2: no metrics for 3 minutes · since 11 Nov 14:02
• Disk / on bpvps2: 93% full · since 11 Nov 14:02
> Do: `ssh bp-bpvps2 'df -h; docker system df'` and see what grew: images, logs or a volume
Runbook · Silence all
```

🔴 critical, 🟠 warning, 🔵 info. (Discord draws the card's side bar red whenever anything in
it is firing, whatever the severity; the dot is the one to read.) The title is the rule's name
when every alert in the message comes from one rule, otherwise the host. A line reading
**no data** or **query error** means the *check* could not be evaluated — not that the thing it
watches is down. A critical still firing is repeated every 4 hours, a warning once a day.

`container-down-<host>` **names every container** on the host. A rule over all containers at once
cannot work: a stopped container's series just stops, and Grafana treats a vanished series as
resolved. CI fails when a compose file on the host defines a container the rule does not name.
The monitoring stack's own containers are exempt — an agent cannot report its own absence.

### Rules we did not write: Grafana Asserts (#43)

The stack carries **664** alert and recording rules (counted 2026-11-11). **37 of them are
ours** — `Monitoring` (31) and `Apps` (6), the two tables above. Every other one is generated by
Grafana Cloud's **Asserts** app (`grafana-asserts-app`, shown in the UI as "Knowledge graph"),
which writes 613 rules into the `knowledge-graph` folder and 14 into
`frontend-observability-asserts`.
`grafana-apply.py` neither created them nor can reconcile them, and nothing in this repository
reads them: our only two dashboards are `Monitoring/Endpoints` and `Monitoring/Hosts`, and no
rule, dashboard or script here references Asserts.

**What was wrong.** One rule, `asserts_up` in the `AssertsHealth` group, sat firing from
2026-09-16 to 2026-09-20 with no summary, no runbook and no owner — only a `__value_string__`
of `value=1`. It was never going to stop: its query is the literal expression `1`, so it is a
heartbeat that Asserts implements *as a permanently firing `info` alert*. A red line that is
always there is a red line nobody reads, which is how a real alert gets skipped.

**What we did, and why it is not "disable the plugin".** The decision was to stop using Asserts
(option 1 in #43 — we do not use it, and its rules cost active series). That turned out not to be
reachable from here:

- `POST /api/plugins/grafana-asserts-app/settings` with `enabled: false` returns
  **`Cannot disable auto-enabled plugin`**. The plugin is `autoEnabled: true` — Grafana Cloud
  forces it on for the stack, and no stack-level token can turn it off.
- Uninstalling it is a **grafana.com Cloud API** operation, not a stack one. `.env` holds only
  `GRAFANA_SA_TOKEN` (a stack service-account token) and `GRAFANA_SM_TOKEN`; there is no
  grafana.com Cloud Access Policy token, so the only remaining path is the Grafana Cloud portal
  by hand.

So the `AssertsHealth` **rule group was deleted** instead, on 2026-09-20. The other ~613 Asserts
rules were left alone: none of them fire, so none of them pollute the alert list, and deleting
them buys nothing while the plugin that regenerates them is still on.

> ⚠️ **Deleting a plugin-generated rule group needs a different API.** The normal provisioning
> route, `DELETE /api/v1/provisioning/folder/<uid>/rule-groups/<group>`, fails **409
> `provenanceMismatch`**: these rules carry provenance `classic-converted-prometheus`, not
> `classic-api-provisioning`. The one that works is the Prometheus-conversion API, keyed on the
> folder **title**, not its uid:
>
> ```bash
> curl -X DELETE -H "Authorization: Bearer $GRAFANA_SA_TOKEN" \
>   "$GRAFANA_URL/api/convert/prometheus/config/v1/rules/knowledge-graph/AssertsHealth"
> ```

**If `asserts_up` comes back**, the plugin has regenerated it, and the delete above is a
treatment rather than a cure. The cure is then to uninstall `grafana-asserts-app` from the
Grafana Cloud portal (Administration → Plugins, or grafana.com → the stack → Plugins). Re-run
the delete to buy time, and do not silence it open-endedly — a silence with no expiry is the
same permanent-red-line problem wearing a different hat.

> ⚠️ **It did come back: `asserts_up` has been firing again since 2026-10-08** (found by the #54
> audit, still firing on 2026-11-11). It reaches no human — see the next paragraph — so it is
> noise in the rule list rather than in Discord, but the check below prints it, and will until
> the plugin is uninstalled in the portal or the group is deleted again.

**The plugin's frontend alerts reach nobody, and that is the decision (#54).** The 14 rules in
`frontend-observability-asserts` (`Frontend*Breach` and friends) fired 19 times between
2026-10-21 and 11-11. Every plugin-generated rule routes to the plugin's own contact point,
`grafana-insight-processor` — a webhook back into Asserts — and none carries our `severity`
routing to Discord. They are **knowingly ignored**: nobody tuned their thresholds, they cannot
be edited from this repository, and booking's frontends already have checks we did write
(`off_platform:` under "External checks"). If frontend performance alerts are ever wanted, they
are written here as our own rules with `app: booking`, not adopted from the plugin.

**How to check the list is still clean.** Nothing firing but `asserts_up` (see above) and
whatever you already know about is the whole test:

```bash
curl -s -H "Authorization: Bearer $GRAFANA_SA_TOKEN" \
  "$GRAFANA_URL/api/prometheus/grafana/api/v1/rules" \
| python -c "import sys,json;d=json.load(sys.stdin);print([g['file']+'/'+r['name'] for g in d['data']['groups'] for r in g.get('rules',[]) if r.get('state')=='firing'] or 'firing: NONE')"
```

### Where an alert lands

Two Discord channels, one routing tree. The rule's **`app` label** decides, and nothing else:

| A rule labelled | goes to contact point | because |
|---|---|---|
| no `app` label | `discord` | it is infrastructure — a host, a container, a certificate |
| `app: booking` | `discord-booking` | booking-system's own alerts, in their own room |

Severity only sets the pace, never the destination — both channels run the same three tiers,
written once in `grafana/alerting/notifications.yml` and merged into both:

| Severity | First message after | A changed group is re-sent after | Still firing: repeated every |
|---|---|---|---|
| `critical` | 10 s | 5 min | 4 h |
| `warning` | 1 min | 10 min | 24 h |
| `info` | 5 min | 30 min | 24 h |

Alerts are grouped by **folder and host** (#54), so one host's incident is one message that
updates as alerts join or clear. An alert with no severity, or a misspelled one, matches no tier
and is delivered by the root on the `critical` timings; CI fails a rule whose severity has no
route, so that is a safety net rather than a path.

**The label is the contract, not the folder.** A booking rule filed in the `Apps` folder but
missing `app: booking` is not silent — it arrives in the infra channel, which is the wrong room
and harder to notice than silence. Every rule in `grafana/rules/booking.yml` carries
`app: booking` in its static `labels:`, beside `severity`.

The booking alerts that land in the **infra** channel on purpose are every `endpoint-down-*` over
a booking name — `api.dev.reservetoday.app` / `api.reservetoday.app` (the `2m` rule), and since
#37 the four `off_platform:` frontend names (the `15m` one). Those rules are split by **cadence**,
not by app, so neither carries an `app` label. See "Alerts", above.

**Why the frontend checks did not get `app: booking` (#37).** A label is a property of a *rule*,
not of a series, and `endpoint-down-15m` is a single rule over every `probe_success` series at
that cadence. There is no way to label four of its instances and not the others. Routing a
frontend outage to
`#booking` would mean a second, job-scoped copy of a rule whose window, `for`, `noDataState` and
probe-consensus reading were all argued out once — two rules over the same series, two Discord
messages per outage, two thresholds to keep in step. `grafana/rules/booking.yml` §3 already
refused exactly that trade for the booking **API**, which is the louder of the two. The frontends
follow the API rather than invent a third answer: infra channel, no `app` label. If per-app
routing for endpoint checks is ever wanted, the honest fix is to make `endpoint-down-*` carry the
app as a label on the **check** (`sm_check_info`) and route on that — a change to the rules and to
`grafana-apply.py`, not four hand-labelled duplicates. #42's `cadence` label is that mechanism
already working once: a property of the check, joined in and matched on.

**Order in the tree is load-bearing.** Grafana stops at the first matching sibling policy, and
every app alert also carries a `severity`, so the `app` routes sit *above* the severity routes; an
app route placed below them would never be reached. `scripts/test_grafana_apply.py` fails the
build if that order is ever inverted. Why, with citations:
`docs/research/grafana-multi-app-alert-routing.md`.

Adding the next app is four things and no redesign — see `docs/grafana-organization.md`, "A new
app = a webhook, a contact point, a route, a label".

### What each alert means, and the first three things to check

Replace `<host>` with the alert's `host` label. Every alert names it.

**`container-down-<host>`** — a container is gone: stopped, removed, or crash-looping too fast to
report. It only fires while the host's own metrics are arriving, so it is never "the agent died".
1. **Is it every container on the host at once?** Then Docker itself restarted or the host
   rebooted: `ssh bp-<host> 'uptime; docker ps -a'`. (A dead agent or an unreachable host is
   `metrics-stale-<host>` instead, and this rule stays quiet.)
2. `ssh bp-<host> 'docker ps -a --filter name=<container>; docker logs --tail 100 <container>'`.
3. A deploy in progress? `docker compose up` recreates containers; a few minutes of absence during
   a deploy fires this. Silence deploys you plan.

**`container-restarting`** — a container is crash-looping; it is up often enough that
`container-down` stays quiet.
1. `ssh bp-<host> 'docker logs --tail 100 <container>'` — the reason it dies is usually the last
   lines before each start.
2. Did its image or `.env` just change? `docker inspect <container> --format '{{.Created}} {{.Config.Image}}'`.
3. Does a dependency answer (its database, `unbound` for stalwart)? `docker ps` on the same host.

**`disk-warning` / `disk-critical`** — a real filesystem is filling.
1. `ssh bp-<host> 'df -h; docker system df'`.
2. Old images: `docker image prune -af` is what every deploy already runs; build cache:
   `docker builder prune -f`. Container logs: `docker ps -q | xargs docker inspect --format '{{.LogPath}}'`
   (size them as root).
3. On bpvps1, the mail store (`stalwart_stalwart-data`, 7.3 GB on 2026-09-14) and backup cache
   (`backup_restic_cache`) are the large volumes: `docker system df -v`.

**`memory-high`** — sustained, not a spike.
1. Hosts dashboard → "Memory by container" for the last hour: which one grew?
2. `ssh bp-<host> 'free -m; docker stats --no-stream'`.
3. bpvps2 has 4 GB and two booking instances; a leak in `booking-be-*` is the usual suspect. A
   restart of the grown container buys time, not a fix.

**`postgres-connections`** — near the point where new connections are refused.
1. `ssh bp-bpvps2 'docker exec <container> psql -U "${POSTGRES_USER:-postgres}" -d postgres -c "select usename, application_name, state, count(*) from pg_stat_activity group by 1,2,3 order by 4 desc"'` — read only.
2. Many `idle` from one app: its pool is leaking or oversized. `idle in transaction`: a stuck request.
3. Did a deploy just double the pools (old and new containers both up)? That resolves on its own.

**`mail-port-down`** — bpvps1 is not answering mail on that port, as seen from bpvps2.
1. `ssh bp-bpvps1 'docker ps --filter name=stalwart; docker logs --tail 50 stalwart'`.
2. `scripts/verify-mail.sh blueprintdigital.my` — the full mail check, inbound leg via another host.
3. Every port at once and Stalwart looks healthy: the Hostinger firewall group 319466 (shared with
   bpvps2), or a Stalwart ban on bpvps2's address — see "Mail ports" above.

**`endpoint-down-2m` / `endpoint-down-15m`** — a public name fails from the Grafana probe, twice
in a row. The uid says the cadence, so it also says how stale the news is: up to ~31 minutes on
the `15m` rule.
1. **Every name on the host at once?** Traefik or the host: `ssh bp-<host> 'docker ps; docker logs --tail 50 traefik'`.
   A multi-argument `Host()` kills a router silently — it is in that log.
2. One name: its container (`container-down` alongside?), its router rule, its DNS record.
3. `curl -sv https://<name>/ -o /dev/null` from anywhere but the host.

**`probe-results-stale`** — no Synthetic Monitoring check has reported for half an hour. No site
is known to be down; the monitor is blind, and every `endpoint-down-*` and `tls-expiry*` alert
with it (they keep their last state meanwhile).
1. Grafana → **Testing & synthetics → Checks**: are the checks enabled and running?
2. Is `logs-dropped` firing? When Loki refuses logs the probe loses samples too (October 2026).
   `sm-executions-pace` at 100% stops every check until the 1st.
3. status.grafana.com, region `prod-ap-southeast-1`; the Singapore probe is the only one we use.

**`tls-expiry` / `tls-expiry-critical`** — a certificate has not renewed in over a week of
trying (warning, 7–20 days left), or has under 7 days left (critical).
1. Which renewer owns the name: the table under "External checks".
2. acme.sh names: `vps/bpvps1/stacks/stalwart/README.md`. `le-tls` names: `docker logs traefik | grep -i acme`
   on that host; the record must be DNS-only.
3. `echo | openssl s_client -servername <name> -connect <name>:443 2>/dev/null | openssl x509 -noout -enddate`.
4. **`le-tls` renewal failing with a challenge error for a name you retired?** Traefik renews
   the whole stored certificate, every name on it, and one name that now points elsewhere fails
   all of them. That was `api.dev.reservetoday.app` in November 2026: its stored certificate
   still carried `api.staging.reservetoday.app`, which had moved to Vercel. Fix, on that host:
   back up `acme-tls.json` in the `traefik-letsencrypt` volume, delete the certificate entries
   that carry the retired name, restart Traefik (~20 s of routing), and confirm the new
   certificate's names with the `openssl` line above plus `-ext subjectAltName`.

**`backup-stale-<host>` / `backup-critical-<host>`** — a backup target has not succeeded for a
night (warning), or for two (critical). Runbook: [`backup-restore.md`](backup-restore.md).
1. `ssh bp-<host> 'docker logs --tail 100 backup'`.
2. `docker exec backup /app/bin/backup.sh` runs it now, with output.
3. No target label at all: `backup.prom` is gone or the agent cannot read it — `textfile-unreadable`
   or `container-down` alongside says which.

**`tailscale-key-expiry`** — a node will drop off the tailnet on the date shown, and with port 22
closed that means console-only recovery.
1. Tailscale admin console → **Machines** → the host → **⋯ → Disable key expiry**.
2. `ssh bp-<host> 'docker exec probes /app/bin/probe.sh tailscale'` — rewrites the file now; the
   alert resolves on the next evaluation.
3. A tag does **not** disable expiry on its own. If the node was re-authenticated, check the other hosts too.

**`probes-stale-<host>`** — a probe job stopped, so the alert it feeds is blind. The `probe` label
says which (`docker` → `container-restarting`, `postgres` → `postgres-connections`, `mail` →
`mail-port-down`, `tailscale` → `tailscale-key-expiry`).
1. `ssh bp-<host> 'docker ps --filter name=probes; docker logs --tail 50 probes'` — a failing job logs why.
2. Run it by hand: `docker exec probes /app/bin/probe.sh <probe>`; the exit status and message are the answer.
3. `probe=mail` on bpvps1: someone set `MAIL_PROBE_TARGET` there. It refuses by design; unset it.
   No `probe` label at all: the `probes` container is gone.
> **`probe=tailscale` after a Tailscale update was a false alarm for nine days** (2026-11-02 to
> 11-11, both hosts). The container mounted `/run/tailscale`, which systemd deletes and recreates
> when `tailscaled` restarts, so it kept looking at the deleted directory. It now mounts the
> host's `/run` at `/host-run` instead (#54). **Proven on bpvps1, 2026-11-11:** `systemctl
> restart tailscaled` recreated `/run/tailscale` (new timestamp 08:30:30 UTC), and the `probes`
> container — not restarted, up nine minutes — saw the new socket and `probe.sh tailscale`
> exited 0. If "tailscaled LocalAPI did not answer" ever returns:
> `docker exec probes ls -l /host-run/tailscale/`.

**`textfile-unreadable`** — a `*.prom` file is malformed, so that producer's metrics stopped.
1. `ssh bp-<host> 'docker logs --tail 50 alloy'` names the file.
2. The usual cause is a producer writing in place instead of `tmp` + `mv`.
3. Contract: [`textfile-metrics.md`](textfile-metrics.md).

**`series-budget`** — something new is expensive.
1. Explore → `grafanacloud-prom`: `topk(10, count by (__name__) ({__name__=~".+"}))`.
2. The last change to a `metrics.allowlist`, or a new container on several networks.
3. The Synthetic Monitoring checks count too: 11 names × 1 probe since #42.

**`logs-pace`** — at the last 24 hours' rate, this month's logs pass the allowance before the
1st. This is the early one: it fires on the first day of a bleed, while there is still a month
to save. It stays on for up to 24 hours after the fix, because the window still holds the bleed.
1. Which stream? Explore → `grafanacloud-logs`:
   `sum by (host, container, op) (bytes_over_time({host=~".+"}[1h]))`. A row with no `container`
   is Database Observability; its `op` says which collector.
2. Cut it at the source the same day: the collector's interval or switch in
   `db-observability/config.alloy`, or a `stage.drop` in `monitoring/config.alloy`. Stopping the
   `db-observability` container is a safe, reversible stopgap.
3. Did a guard stop working? `bash scripts/test_log_pipeline.sh`, and "Budget" above for what
   each stream should measure.

**`sm-executions-pace`** — Synthetic Monitoring is on pace to use over 90% of the month's
100,000 executions. At 100% every check stops until the 1st, and every endpoint and certificate
alert goes blind.
1. What changed? `git log -p grafana/synthetic/endpoints.yml` — a new name, a faster cadence, a
   second probe. The arithmetic is at the top of that file.
2. Slow a check or drop one there, then `python scripts/grafana-apply.py`.
3. Portal → Usage, for Grafana's own count.

**`dbo11y-hours-pace`** — Database Observability is on pace to pass its included host-hours
(2,232 a month: three instances). Two booking Postgres instances use about 64%.
1. Explore → `grafanacloud-usage` → `grafanacloud_instance_active_dbo11y_instance_count`.
2. More than three: take one out of `vps/bpvps2/stacks/db-observability/config.alloy`.

**`logs-quota-budget`** — this month's logs are over 80% of the plan's allowance (50 GB on the
free tier), so at the wrong stream's pace the rest of the month's logs are a day or two from being
refused. Also fires if the usage figure itself cannot be read, because then nothing else warns.
The counter resets on the 1st, UTC, and this resolves then. (infra#40; the rule is
`grafana/rules/ingestion.yml`, and reads `grafanacloud-usage`, which does not depend on the agents
or on Loki.)
1. Explore → `grafanacloud-usage` → `grafanacloud_org_logs_usage` (GB so far this month) against
   `grafanacloud_org_logs_included_usage`.
2. Which stream grew? Explore → `grafanacloud-logs`:
   `sum by (host, container) (bytes_over_time({host=~".+"}[1d]))`. Look at a day that was fully
   ingested — once the allowance is spent the newest lines are the ones that never arrived. The
   usual cause is a new or noisier stream (the 2026-10-09 one was `query_details`' query text, 6 GB a day; trimmed since #54).
3. Cut the stream at the source (`config.alloy`'s `loki.process "select"`, or the collector's own
   switch) — do not wait for the 1st. A firing `logs-dropped` alongside means it is too late for
   this month; then it is about not losing the next one.
4. "The usage figure cannot be read": Connections → Data sources → `grafanacloud-usage` → Test.
   Grafana Cloud's own datasource, so check its status page before suspecting this repo.

**`logs-dropped`** — Loki is refusing log pushes right now. The lines are gone, not delayed, and
every log-based alert (`booking.yml`: `booking-error-rate`, the Stripe-webhook rule, the cron
heartbeats) reads a stream with holes or nothing in it. Once the allowance is spent the cron
heartbeats (`bk-job-*`) stay quiet on purpose — one cause, one alert — so **this alert firing
with usage at 100% means they are blind, not healthy**. (A short burst under 100% does not
stand them down.) Metric-based alerts are unaffected. A warning, not a critical: once
the allowance is spent there is nothing to do until the 1st, and the right response is a silence
that ends then. Fires on
`grafanacloud_logs_instance_discarded_bytes_per_second{reason="rate_limited"}` at any value over
the last 15 minutes, so it resolves about 15 minutes after the last drop. `greater_than_max_sample_age`
is not counted: a first deploy replays old logs and Loki refuses the oldest, once, with no loss.
No Data is `OK` — the series exists only while something is refused, so absence is health
(`logs-quota-budget` covers the datasource vanishing).
1. **Is the allowance spent?** `grafanacloud_org_logs_usage` ≥ `grafanacloud_org_logs_included_usage`
   (Explore → `grafanacloud-usage`). Then Loki's limit for the tenant is **0 bytes/sec** until the
   1st, UTC: nothing ships and nothing can be done from here but stop the stream that filled it, so
   the next month is not lost the same way. This is what happened on 2026-10-09.
2. Usage under the allowance: a burst over the per-second limit. `docker logs --tail 20 alloy` on
   each host shows the `429` and the limit it quotes; `grafanacloud_logs_instance_bytes_received_per_second`
   shows who sent a spike. A deploy replay on a new container is the usual one-off.
3. While it fires, treat every "no log line" alert as unproven rather than as a finding.

**`metrics-stale-<host>`** — nothing from that host's `alloy` has reached Grafana Cloud for over
five minutes, so every metric-based alert for the host is blind. This is the alert that was missing
on 2026-09-20, when the agents' token was revoked and three and a half hours went by in silence
(infra#40). Grafana evaluates it against what Grafana has received, so it needs nothing from the
agent, the token or the host. It counts `node_memory_MemTotal_bytes{host="<host>"}` samples over
3 minutes (3 when healthy) and fires at 0, held 2 minutes; `or vector(0)` and `noDataState:
Alerting` mean an empty answer is a failure too, never health. It resolves on the first sample
back, a minute or two after the agent ships again. `container-down-<host>` stays quiet while
this fires (#54), and so do `probes-stale-<host>` and `backup-stale-` / `backup-critical-<host>`:
each requires the host's metrics to be arriving, so a dead agent is this one alert and not a
dozen — and containers, probes and backup heartbeats are **unwatched** until it resolves. A
`container-down` that was already firing when the agent died will say RESOLVED at that moment;
read it as "no longer known", not as "back".
1. **Both hosts at once?** Then it is the one thing they share: the `GRAFANA_CLOUD_API_TOKEN`
   (revoked, expired, or rotated without recreating the agents) or Grafana Cloud.
   `ssh bp-<host> 'docker logs --tail 20 alloy'`: `status=401 ... invalid token` is the token, so
   follow "Rotating `GRAFANA_CLOUD_API_TOKEN`" below. A `429` is the logs allowance
   (`logs-dropped`), which does not stop metrics, so it is not why this fired.
2. **One host:** its agent or the host. `ssh bp-<host> 'docker ps -a --filter name=alloy; docker
   logs --tail 50 alloy'`. A stopped or crash-looping `alloy`: `cd /root/stacks/monitoring &&
   docker compose up -d alloy`. No SSH at all: the host or the tailnet (Hostinger console).
3. A `401` on one host only: that host's `/root/stacks/monitoring/.env` holds a different token
   from the other's. Someone rotated half-way.

**`metrics-received-zero`** — Grafana Cloud's metrics instance received no samples at all for ten
minutes. Read from `grafanacloud-usage` (`grafanacloud_instance_samples_per_second`), which Grafana
writes about the account, so it depends on neither agent nor the metrics query path. **It is not
the token alarm:** Synthetic Monitoring publishes with its own credential, and on 2026-09-20, with
both agents refused, the instance still received ~23 samples/s (26 before). So this fires only
when *nothing* arrives, from anyone.
1. status.grafana.com, region `prod-ap-southeast-1`; the portal's usage and billing pages (a
   suspended or downgraded account looks like this).
2. `metrics-stale-<host>` firing on both hosts at the same time is the expected companion. If it
   is not, the usage pipeline is wrong, not ingestion: check the next item.
3. "The received-samples figure cannot be read": Connections → Data sources →
   `grafanacloud-usage` → Test (and `logs-quota-budget` will be saying the same).

**`textfile-canary-stale`** — only expected during the seam test. Delete `canary.prom`.

**`booking-error-rate`** — a `booking-be` instance is logging more errors than a healthy one
does. The backend writes one `level=error` line per unhandled error (booking-system#162), so this
counts errors, not chatter. The `container` label says which instance.
1. Explore → `grafanacloud-logs`:
   `{container="<container>", level="error"} | json` over the last 15 minutes. Group by
   `requestId` first — one broken request retried is not the same incident as many failing.
   Then `tenantId`, which is **always an id, never a studio's name**.
2. **Did something deploy in the last few minutes?** That is the usual cause. The image tag:
   `ssh bp-bpvps2 'docker inspect <container> --format "{{.Config.Image}} {{.Created}}"'`.
3. Is it downstream? `booking-db-<env>` in `docker ps`, `postgres-connections` firing alongside,
   or the errors all naming one outbound call (Stripe, R2, Resend) in the line.
> ⚠️ **The threshold — 20 lines in 5 minutes — is a starting guess, not a measurement.**
> booking-system#166 asks for it to be set from a week of staging data, and no such week existed
> when the rule was written. Read the first weeks of firings as calibration, and change the number
> in a commit that says which data it came from. "Tune or delete" below applies to it first.

**`booking-stripe-webhook-failed`** — the Stripe webhook route logged an error, so Stripe believes
it delivered an event the booking system never recorded: a payment, a refund or a subscription
change may be missing. Any single line fires this.
1. Explore → `grafanacloud-logs`:
   `{container="<container>", level="error"} | json | webhook="stripe"` — the line carries
   `eventId` and `eventType`.
2. Stripe dashboard → **Developers → Webhooks → the endpoint** → that event: Stripe's own view of
   the delivery and its retries.
3. Once the handler is fixed, **resend the event from the Stripe dashboard**; the handler is the
   only thing that writes that state. A rejected *signature* logs at `warn` and does not fire this
   rule — if signatures are being refused, the endpoint secret is wrong, not the handler.

**`booking-stripe-call-failed`** — the backend called Stripe and got an error, or no answer in 8
seconds. A member may not have been able to pay. Any single failure fires this.
1. Explore → `grafanacloud-logs`:
   `{container="<container>", level="warn"} |= "outbound call" | json | vendor="stripe"`. `op` says
   what was being done and `err_type` why it failed.
2. `outcome="timeout"`, or failures across many `tenantId`s: check status.stripe.com.
3. Every failure on one `tenantId`: that studio's Stripe account or key. `StripeAuthenticationError`
   means the key was revoked or replaced.

**`bk-job-<job>-<stg|prd>`** — the backend's cron scheduler has not written a `cron job ok`
line for that job in 2 hours (it writes one every 15 minutes), and the logs allowance is not
spent. The rule's title names the job and the instance.
1. Is the container even up? `ssh bp-bpvps2 'docker ps --filter name=booking-be-<env>; docker logs
   --tail 100 booking-be-<env> | grep -i cron'`. A crash-loop shows up as `container-restarting`
   in the infra channel at the same time.
2. Explore → `grafanacloud-logs`:
   `{container="booking-be-<env>"} |= "cron job" | json | job="<job>"` — a run that *failed*
   logs `cron job failed` at `error` instead, which is a different problem from a run that never
   happened, and `booking-error-rate` may be firing too.
3. **Both jobs for one instance at once** means the scheduler or the process, not the job.
   One job alone means that job's handler is throwing before it can report.
> **What this rule does and does not prove.** The two daily jobs are registered on a shared
> 15-minute slot grid (`be/src/jobs/local-time.ts`), and each tick logs `cron job ok` whether or
> not any Tenant's local hour was due — the per-Tenant work is decided inside the run. So this is
> a **heartbeat that the scheduler is alive**, 96 lines a day per job (measured 2026-11-11), and
> 2 hours of silence — eight missed ticks — means the scheduler stopped. The window was 25 hours
> until #54, on the belief that the line was daily. It is **not** evidence that a given Tenant's daily run
> happened: a job whose per-Tenant pass is quietly doing nothing keeps this rule green. Proving
> that belongs in the application's own checks, not here.

### Tune or delete

> **Any alert that fires twice without a real problem is tuned or deleted the same week.**

This is the rule that keeps the system trusted. An alert people have learnt to ignore is worse than
no alert: it trains the reflex that dismisses the real one. So when an alert fires and nothing was
wrong, write it down (date, rule, why it was not real) in the issue tracker. On the second one:
change the threshold, the `for`, or the query — or delete the rule — in a commit that says which
false alarms it answers. "Leave it and see" is not an option; a silence is not a tune.

Delivery is **Discord only**: two contact points, `discord` and `discord-booking`, and no email
contact point exists (checked against the account, 2026-11-11). Phone push is the Discord app's
own notification. **No webhook or address is committed here** — this repository is public.

## Operating it

### First-time setup (once per Grafana Cloud stack)

1. In the portal, create an **access policy** with scopes `metrics:write` and `logs:write`, and a
   token under it (today's policy is `vps-agents-write`; replacing its token is "Rotating
   `GRAFANA_CLOUD_API_TOKEN`" below). From the stack's **Details** page take the Prometheus
   remote-write URL and user (instance ID) and the Loki push URL and user.
2. Put them in **each host's GitHub Environment** (`bpvps1` and `bpvps2`) on
   `Blueprint-Agency/infrastructure`, per the `provision` skill — not org level, where every other
   repo in the org could read the token. Variables `GRAFANA_CLOUD_PROM_URL`,
   `GRAFANA_CLOUD_PROM_USER`, `GRAFANA_CLOUD_LOKI_URL`, `GRAFANA_CLOUD_LOKI_USER` (endpoints and
   instance IDs, not secret); secret `GRAFANA_CLOUD_API_TOKEN`. An unset one fails the deploy by design.
   bpvps2 also needs secrets `DB_O11Y_STAGING_PASSWORD` and `DB_O11Y_PROD_PASSWORD` for its
   `db-observability` stack — see "Database Observability" for the order.
3. Create a **service account** (Editor) and token for `grafana-apply.py`; put `GRAFANA_URL` and
   `GRAFANA_SA_TOKEN` in the local `.env`.
4. Open **Testing & synthetics → Synthetics** once, which initialises Synthetic Monitoring on the
   stack. Under its **Config** page take the **backend address** and generate an **access token**;
   put them in `.env` as `GRAFANA_SM_URL` (`https://` + the address) and `GRAFANA_SM_TOKEN`.
5. Configure alert delivery in the console — **Grafana's own paths only** (#22: no second
   alerting vendor, so no Telegram, ntfy or Pushover):
   **Contact points and the routing tree are a file** — `grafana/alerting/notifications.yml`,
   applied by `grafana-apply.py` like the dashboards and rules. The only manual part is
   creating each Discord webhook (Server Settings → Integrations → Webhooks → New Webhook) and
   putting its URL in `.env` — `DISCORD_WEBHOOK_URL` for infrastructure,
   `DISCORD_BOOKING_WEBHOOK_URL` for booking-system's own alerts. They are credentials and this
   repository is public, so they never go in the yaml; an unset one fails the apply rather than
   creating a contact point that silently delivers nothing.

   As configured on 2026-09-14, extended 2026-09-20: two contact points, `discord` (infra) and
   `discord-booking`, identical in format and differing only in webhook. Both run the same three
   severity tiers: `critical` → 10s group wait (the `endpoint-down-*` timing in
   `grafana/rules/endpoints.yml` needs it), `warning` → 1m, `info` → 5m and a day between
   repeats, because `info` is the textfile canary and it is *meant* to fire during the seam test.
   Repeats and grouping changed in #54: "Where an alert lands" has the table. Both channels
   were sent a test message with the current template on 2026-11-11 and both delivered; the
   infra one was read in Discord. **Still to be looked at by a person: the booking channel's
   copy, and what the phone's lock screen shows for an embed.**

   > ⚠️ **Discord will not reliably wake anyone at 2am** — phone Do Not Disturb silences it.
   > Set that server to "All Messages" and add it to the DND exceptions, or accept that an
   > overnight critical is read in the morning. Email is **not** configured yet; when it is,
   > `critical` should gain an email integration beside the Discord one.

### Applying dashboards and rules

```bash
set -a; . ./.env; set +a
python scripts/grafana-apply.py --dry-run
python scripts/grafana-apply.py
```

CI does **not** apply them — apply after merging. A `grafana/` change triggers only the drift job.

The first apply that carries `grafana/rules/booking.yml` creates the **`Apps`** folder as well as
`Monitoring`, and changes both booking API checks' target from `/` to `/health` (matched on job =
the hostname, so the checks are updated, not recreated). Read the printed plan first.

### Silencing during planned work

Grafana Cloud → **Alerts & IRM → Alerting → Silences → New silence**, matcher `host=<host>`
(and `container=<name>` to narrow it), with an end time. `mail-port-down` carries `host=bpvps1` —
the mail host, not the prober — so a bpvps1 silence covers it. Never pause the rule itself — a
paused rule is easy to forget; a silence expires.

### Silencing something you know about and cannot fix yet

**Acknowledged, and it has to wait until a date = a silence that ends on that date** (#54). The
logs allowance is spent until the 1st; a certificate is waiting on someone else's DNS change; a
part is on order. Do not leave it repeating and do not mute the channel — the first trains you
to ignore the room, the second hides the next real thing.

- **"Silence all"** at the bottom of a Discord message opens the silence form already filled in
  with that message's folder, host and severity (and its rule, when the message is about one
  rule). Read the matchers before saving: a message about several rules gives a silence that
  covers *every* alert of that severity on that host, including ones that have not fired yet.
  Narrow it with `alertname=` if that is not what you mean. A message with no host and more
  than one rule in it (the account-wide budget alerts) offers **"Silence the first"** instead,
  Grafana's own one-alert link: a group silence there would have covered both hosts.
- **Always set the end**, to the date the thing can be fixed or will fix itself, and write the
  reason in the comment. A silence with no end is the permanent red line again, wearing a hat.
- When it expires and the alert is still firing, it speaks again. That is the point.

### Rotating `GRAFANA_CLOUD_API_TOKEN`

One token, under the `vps-agents-write` access policy (`metrics:write`, `logs:write`), shared by
**three containers on two hosts**: `alloy` on bpvps1, `alloy` on bpvps2, and `db-observability` on
bpvps2. On 2026-09-20 the old token was revoked while its replacement was being made. Every agent
got `401` and dropped everything for three and a half hours, and nothing alerted (infra#40).
`metrics-stale-<host>` now fires about ten minutes into a mistake like that. The order below is
there so the mistake does not happen: **new token everywhere, proven, and only then revoke the
old one.**

It lives in two places, and both must change:

| Where | Why it matters |
|---|---|
| Secret `GRAFANA_CLOUD_API_TOKEN` in the **`bpvps1` and `bpvps2` GitHub Environments** on `Blueprint-Agency/infrastructure` | `deploy-infra.yml` writes it into each stack's `.env` from `ci/env.ci`, and **CI-owned keys win the merge**. Fix only the hosts, and the next deploy that touches `monitoring` or `db-observability` puts the old token back. If the old one is revoked by then, that is 2026-09-20 again |
| `GRAFANA_CLOUD_API_TOKEN=` in `/root/stacks/monitoring/.env` on **both hosts**, and `/root/stacks/db-observability/.env` on **bpvps2** | CI deploys only on a push that touches a stack (there is no manual trigger), so a new secret reaches no host by itself. The running containers keep whatever they were **created** with |

> ⚠️ **`docker restart` is not enough.** A container's environment is fixed when it is
> *created*. A restart reuses it, old token and all, and `docker compose up -d` recreates only
> when it notices the change. `--force-recreate` makes it unconditional. This is the step that is
> easy to miss.

1. **Create the new token. Do not touch the old one.** Grafana Cloud portal → Administration →
   Users and access → **Cloud access policies** → `vps-agents-write` → **Add token**. Name it with
   the date (`vps-agents-YYYY-MM-DD`). Copy it once; it is not shown again. If you give it an
   expiry, write the date in this section: **nothing warns before a token expires.** Reading
   token metadata takes a grafana.com Cloud Access Policy token, and this repository holds none
   (see "Rules we did not write"). `metrics-stale-<host>` fires ~10 minutes *after* expiry.
2. **GitHub Environments**, both. Each command prompts for the value and echoes nothing:
   ```bash
   gh secret set GRAFANA_CLOUD_API_TOKEN --env bpvps1 -R Blueprint-Agency/infrastructure
   gh secret set GRAFANA_CLOUD_API_TOKEN --env bpvps2 -R Blueprint-Agency/infrastructure
   gh secret list --env bpvps1 -R Blueprint-Agency/infrastructure   # "Updated" is today; same for bpvps2
   ```
3. **Each host's `.env`, then recreate.** bpvps1: `monitoring`. bpvps2: `monitoring` **and**
   `db-observability`. The value is read without echo and handed to `awk` through its
   environment, so it is never on a command line, in `ps`, or in shell history:
   ```bash
   ssh bp-<host>
   umask 077                              # .env.new is never readable by anyone else
   read -rs TOKEN; export TOKEN           # paste the new token
   for stack in monitoring db-observability; do     # bpvps1 has no db-observability: skipped
     cd /root/stacks/$stack || continue
     awk 'BEGIN { FS = OFS = "=" }
          $1 == "GRAFANA_CLOUD_API_TOKEN" { print $1, ENVIRON["TOKEN"]; next } { print }' .env > .env.new
     mv .env.new .env
     svc=$([ "$stack" = monitoring ] && echo alloy || echo db-observability)
     docker compose up -d --no-build --force-recreate --no-deps "$svc"
   done
   unset TOKEN
   ```
   `--no-build` reuses the image already on the host. Both services set `pull_policy: build`, and
   a rotation changes no file that goes into the image. `--no-deps` leaves `probes` alone.
4. **Verify, on each host, a couple of minutes after the recreate.** The `Created` time is now,
   and no `401`. A `429` is the logs allowance, not the token: it means the token was *accepted*.
   ```bash
   docker inspect alloy --format '{{.Created}}'        # and db-observability on bpvps2
   docker logs --since 3m alloy 2>&1 | grep -c 'status=401'   # 0
   ```
   Then in Grafana → Explore → `grafanacloud-prom`:
   `count_over_time(node_memory_MemTotal_bytes{host="<host>"}[5m])` climbs back to 5, and on
   bpvps2 `count by (instance) (count_over_time(pg_up{job="integrations/db-o11y"}[5m]))` lists
   `booking-staging` and `booking-prod`. Both `metrics-stale-*` rules read Normal.
5. **Only now revoke the old token**, on the same access-policy page. Wait two minutes and repeat
   step 4's `grep -c 'status=401'` on all three containers. A `401` now means something still
   held the old token. Put the new one in its `.env` and recreate it, as in step 3.

If it goes wrong half-way, `metrics-stale-<host>` says which host within ten minutes, and its
runbook entry above reads the `alloy` log for you.

### Adding a host

In the same commit (the `provision` skill onboards the host into CI first):

1. Copy `vps/bpvps2/stacks/monitoring/` to `vps/<host>/stacks/monitoring/` — **everything**. Then
   in the new `docker-compose.yml` set `MONITORING_HOST: <host>` (the `vps/hosts.json` key), size
   the `cpus`/`mem_limit` for the host, and remove `MAIL_PROBE_TARGET` unless this host is the mail
   prober. If the host has root-owned stacks, use bpvps1's `ci/post-sync.sh`, which refuses a dir
   not owned by `deploy`.
2. `grafana/rules/containers.yml`: a `container-down-<host>` rule naming every container — run
   `python vps/shared/check-monitoring.py`, it lists the missing ones.
3. `grafana/rules/textfile.yml`: `probes-stale-<host>`, and `backup-stale-<host>` if it runs the
   backup job; `grafana/rules/ingestion.yml`: `metrics-stale-<host>`. All are copies of bpvps1's
   with the host swapped. The generic rules need nothing.
4. If a named volume appears, the host's backup `targets.yml` needs a skip for
   `monitoring_alloy_data` (copy bpvps1's reason).
5. The five `GRAFANA_CLOUD_*` values in the host's GitHub Environment.
6. Or the opposite decision: `no_monitoring: <reason naming what goes unwatched>` in `vps/hosts.json`.

A host with neither a monitoring stack nor `no_monitoring` fails CI.

### Adding an endpoint check

Nothing to add — a new Traefik router on bpvps1/bpvps2 **is** a new check. If its rule uses a
`${VAR}`, give the value under `vars:` in `grafana/synthetic/endpoints.yml`; if it must not be
checked, a `skip:` with a reason there. Then `python scripts/grafana-apply.py`. See "External checks".

### Adding a textfile metric

The producer checklist is in [`textfile-metrics.md`](textfile-metrics.md), "Adding a producer". If
the signal can be read from the host with a `docker` command, a `curl`, or a TCP dialog, it is
probably a new job in `probes/bin/probe.sh` (+ its formatter in `probes/bin/lib.sh` and a case in
`scripts/test_probes_lib.sh`, + a crontab line) on **both** hosts — not a new container.

## Canary tests

bpvps2 is not a staging box: it serves the booking API and `booking-staging` holds real studio
data. bpvps1 is the mail platform. Each test that interrupts anything runs in a **short, announced
window** agreed in advance, and is recorded here.

| Test | How | Result |
|---|---|---|
| Metrics arrive | Dashboard **Hosts** shows bpvps1 and bpvps2 host and container panels | _pending deploy_ |
| Log search | `docker exec backup sh -c 'echo monitoring-canary-<uuid> > /proc/1/fd/1'`, then find it in Explore with `{host="<host>", container="backup"}` — on both hosts | _pending deploy_ |
| bpvps1 root-owned containers visible | `container_last_seen{host="bpvps1"}` lists stalwart, traefik, wordpress; `{host="bpvps1", container="stalwart"}` returns lines | Pre-deploy smoke run on the host, 2026-09-14: cadvisor saw all 8 containers; the log tailer attached to all 8, `last_error` empty. _In Grafana: pending deploy_ |
| Container down | Announced window. `docker stop backup` — serves no public path. Alert fires within ~5 min; `docker start backup`; alert resolves | _pending deploy_ |
| **Disk warning (#25)** | bpvps2, no window needed (48 GB, 13% used on 2026-09-14). `ssh bp-bpvps2 'fallocate -l $(( $(df --output=avail -B1 / \| tail -1) - $(df --output=size -B1 / \| tail -1) / 6 )) /home/deploy/disk-canary'` leaves ~83% used. Pass: `disk-warning` for `/` on bpvps2 fires after ~6 min. Then `ssh bp-bpvps2 'rm /home/deploy/disk-canary'` at once; it resolves. Never let it reach 90% — Postgres lives on that disk | _pending deploy_ |
| Probes, both hosts | `ssh bp-<host> 'docker exec probes sh -c "cat /textfile/*.prom"'` | Image built and every job run on both hosts, 2026-09-14: bpvps2 docker/postgres (7/100 each)/mail (0 failures)/tailscale (no expiry) all rc 0; bpvps1 postgres (none, heartbeat only), tailscale rc 0, mail **refused** as the mail host. _In Grafana: pending deploy_ |
| Rules evaluate | Local pipeline (Alloy v1.19.2 → Prometheus v3.5.0) with fabricated `.prom` files, 2026-09-14: `probes-stale` named exactly the two stale probes; `postgres-connections` 85; `mail-port-down` only the port at 2; all 18 expressions pass `promtool check rules` | done (local) |
| Mail port down | Announced window on bpvps1 — interrupts mail. Not run by default: the prober is proven above, and stopping Stalwart to prove the rule costs real mail. If run: `docker stop stalwart`, alert within ~3 min, `docker start stalwart` | _not scheduled_ |
| Agent overhead | `docker stats --no-stream alloy probes` over a week, both hosts | _pending deploy_ |
| **Traefik stopped → phone alert (#24, the headline test)** | Announced window — interrupts the booking API. Silence nothing. `ssh bp-bpvps2 'docker stop traefik'`, note the time. Pass: `endpoint-down` for `api.reservetoday.app` and `api.dev.reservetoday.app` reaches the **phone** within 5 min, naming **bpvps2**. Then `ssh bp-bpvps2 'docker start traefik'` at once, and confirm it resolves. `container-down-bpvps2` for `traefik` fires too — expected | **PASS, 2026-09-14** (times UTC). `docker stop traefik` 15:07:46. `Public endpoint failing` reached `Alerting` for **both** `api.reservetoday.app` and `api.dev.reservetoday.app` at **15:10:23 — 2 min 37 s**, against a 5 min bar. **The Discord message arrived on the phone**, which is the leg no API check can prove: two lines, `🔴 Public endpoint failing (2)`, naming bpvps2. `docker start traefik` 15:10:23; alert back to `inactive` within ~60 s; both sites answering 200. Traefik was down **2 min 37 s** total. This is the VPS1 failure mode — every container healthy, every domain 404 — and it is now demonstrably caught. **⚠️ Measured at the 60 s / 3-probe cadence, which #42 replaced.** The result stands as history; the timing does not. Re-proof is the row below |
| **`endpoint-down` still fires at the new cadence (#42)** | Announced window, after `scripts/grafana-apply.py` has run and each check has executed once under the new config. Two targets, because the two rules are separate code paths. **`endpoint-down-2m`:** `ssh bp-bpvps2 'docker stop traefik'`, note the time, expect `Alerting` for both `api.*` names within ~7 min, then `docker start traefik`. **`endpoint-down-15m`:** the same on bpvps1's `wordpress` (`blog.kaiteki.my`, no other name depends on it), expect `Alerting` within ~31 min. Pass on each: the alert reaches `Alerting`, names the right host, and returns to `inactive` after the container is back. Fail: it flickers between `Alerting`, `Normal` and `NoData` — that is the stale-window failure the windows exist to prevent | **Applied 2026-09-20**, and the half of this that can be checked without an outage passes: all 15 checks carry the new frequency, one probe and a `cadence` label; each rule's own query, run against Prometheus, matches exactly its own checks (2 and 13) with none orphaned; every rule reads `inactive`, and **no NoData fired** during the changeover. The **outage** half is _pending_ a window |
| **Agent token refused → `metrics-stale-bpvps1` (infra#40)** | bpvps1 only, ~15 min; no public path depends on `alloy`. Recreate only `alloy` with a bad token from a one-off shell override, so the `.env` is never edited: `cd /root/stacks/monitoring && GRAFANA_CLOUD_API_TOKEN=invalid-infra-40 docker compose up -d --no-build --force-recreate --no-deps alloy`. Pass: `status=401` in `docker logs alloy`; `metrics-stale-bpvps1` goes `Pending`, then `Alerting` within ~10 min of the recreate, naming bpvps1; `metrics-stale-bpvps2` stays Normal. Restore with the same command minus the override (the real `.env`): no new `401`, samples back, the rule Normal again. `container-down-bpvps1` fires for every container meanwhile, which is expected: it is the same fact | **PASS, 2026-10-25** (times UTC). `ingestion` group applied 06:09:24, all three new rules Normal at 06:09:40. Last bpvps1 sample in Grafana **06:09:48**. `alloy` recreated with the bad token **06:10:25**, same image, `.env` byte-identical before and after (sha256). `loki.write` logged `status=401 ... authentication error: invalid token` from 06:10:44 and `prometheus.remote_write` `non-recoverable error ... HTTP status 401 Unauthorized ... invalid token` at 06:10:48 (53 samples dropped). `container-down-bpvps1` `Pending` 06:13:00 → `Alerting` 06:14:00 for all 8 containers, as predicted. **`metrics-stale-bpvps1` `Pending` 06:15:40 → `Alerting` 06:19:40: 9 min 15 s after the recreate, 9 min 52 s after the last sample.** The infra `discord` integration's last notify attempt was 06:19:52, with no error; `discord-booking` was never attempted. `metrics-stale-bpvps2` and `metrics-received-zero` stayed Normal. Restored 06:20:03 from the real `.env`: config hash equal to `docker compose config --hash alloy`, token hash equal to the one before the test, zero `401` in the new container. `container-down-bpvps1` Normal 06:21:00, **`metrics-stale-bpvps1` Normal 06:21:40**. `alloy` was refused for 9 min 38 s; bpvps1's metrics for that window are lost, its logs were already being refused by the allowance (`429`) |
| Textfile seam | [`textfile-metrics.md`](textfile-metrics.md), "Testing the seam" — no window needed. Pass: value queryable within a minute; `textfile-canary-stale` fires when left, resolves when refreshed | **Pass, 2026-09-14 on bpvps2** (times UTC). Written 14:04:44, queryable 14:05:44 — 60 s, one scrape interval. Left to age: `Pending` 14:10:32, **`Alerting` 14:11:34 — 6 min 50 s after the write**, ~50 s later than the documented 5 min + 1 min, which is scrape/evaluation alignment, not a missed alert. Rewritten 14:11:46, back to `Normal` 14:13:30 (1 min 44 s). `canary.prom` deleted 14:13:39; series gone and the rule inert by 14:14:55 |
| Backup heartbeat (#27) | Blocked on the seam; run right after it. [`backup-restore.md`](backup-restore.md) | **Negative case observed live, 2026-09-14** — not simulated: bpvps1's backup stack deployed today and its first run is 04:30 KL, so it has no heartbeat yet. `count by (host) (backup_last_success_timestamp_seconds)` returns **bpvps2 only** (1 target, `booking-staging`); bpvps1 has no series. "Backup heartbeat stale on bpvps1" is **firing**, `Alerting` since 13:44:10 UTC — the absence half of the rule, exactly as intended. "Backup heartbeat stale on bpvps2" is **inactive** (`Normal (NoData)` = the query returns nothing, which is health). One host red, one green, each for the right reason. _The positive case — a real heartbeat on bpvps1 going stale and resolving — still needs the first 04:30 run._ |
| TLS days vs `openssl` | Dashboard **Endpoints** → *TLS days left* for `api.reservetoday.app`, against `echo \| openssl s_client -servername api.reservetoday.app -connect api.reservetoday.app:443 2>/dev/null \| openssl x509 -noout -enddate`. Pass: same day count. `openssl` side on 2026-09-14: `notAfter=Nov 7 15:40:49 2026 GMT` (≈54 days) | **Pass, 2026-09-14.** `probe_ssl_earliest_cert_expiry{job="api.reservetoday.app"}` = `1794066049` from all three probes (Singapore, Tokyo, Mumbai) = **Nov 7 15:40:49 2026 UTC**, ≈54.1 days left — **identical to the second** to `openssl`'s `notAfter`. Checked against the raw metric, not the dashboard panel |
| Every name has a check | `python vps/shared/public-endpoints.py` lists 15 names; **Synthetics → Checks** shows the same 15 after apply | repo side: 11 derived names, all answering on 2026-09-14; 4 off-platform frontend names added and answering on 2026-09-20 (#37). Account side _pending_ |
| Off-platform checks exist after apply (#37) | **Synthetics → Checks**: the four `*.reservetoday.app` frontend jobs, each from **Singapore only**, `host=vercel` | _pending the first apply_ |
| Budget after a week | "Budget" above | _pending a week of data_ |
