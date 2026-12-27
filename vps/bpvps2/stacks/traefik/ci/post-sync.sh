#!/usr/bin/env bash
# Run by deploy-infra.yml before `docker compose up`.
#
# `compose up` stops the old Traefik first and starts the new one once the socket proxy is
# healthy. So the proxy has to be proven healthy BEFORE that, and the images already here:
# otherwise a slow pull is downtime, and a proxy that cannot read the Docker socket leaves the
# host with no Traefik at all. Any failure here stops the deploy with the running one untouched.
set -euo pipefail
docker compose config -q
docker compose pull -q
docker compose up -d --wait --wait-timeout 60 socket-proxy
