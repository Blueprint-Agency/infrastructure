#!/usr/bin/env python3
"""Drop KEY=value lines from stdin for the keys named as arguments; print the rest unchanged.

Used by .github/workflows/deploy-infra.yml to leave out the host-wide .env keys a host in
vps/hosts.json lists under `omit_env`. No arguments: everything passes through as it came.

A name nothing on stdin defines is an error, not a no-op: a typo in `omit_env` would
otherwise go on writing the key it was meant to stop.

Usage: ... | omit-env.py [KEY...]
Tested by vps/shared/test_omit_env.py.
"""
import sys

omit = set(sys.argv[1:])
lines = sys.stdin.read().splitlines(keepends=True)
unknown = omit - {line.split("=", 1)[0] for line in lines if "=" in line}
if unknown:
    sys.exit(f"omit_env names {', '.join(sorted(unknown))}, which the deploy does not write")
sys.stdout.write("".join(line for line in lines if line.split("=", 1)[0] not in omit))
