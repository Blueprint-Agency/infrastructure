#!/usr/bin/env python3
"""Self-check for omit-env.py. No network, no host. Exit 0 all pass, 1 otherwise."""
import pathlib
import subprocess
import sys

SCRIPT = pathlib.Path(__file__).with_name("omit-env.py")
ENV = b"BASE_DOMAIN=example.org\nACME_EMAIL=a@example.org\nTOKEN=x=y\nAUTH=u:$$2y$$05\n"
failures = 0


def check(name, args, code, out):
    global failures
    run = subprocess.run([sys.executable, str(SCRIPT), *args], input=ENV, capture_output=True)
    got = run.stdout.replace(b"\r\n", b"\n")
    ok = (run.returncode, got) == (code, out)
    failures += not ok
    print(f"{'ok  ' if ok else 'FAIL'} {name}" + ("" if ok else f": {run.returncode} {got!r} {run.stderr!r}"))


check("no names: byte for byte what came in", [], 0, ENV)
check("named keys are gone, the rest untouched", ["TOKEN", "AUTH"], 0,
      b"BASE_DOMAIN=example.org\nACME_EMAIL=a@example.org\n")
check("a prefix of a key is not that key", ["AUTH"], 0, ENV.replace(b"AUTH=u:$$2y$$05\n", b""))
check("a name the deploy does not write fails", ["TOKN"], 1, b"")
sys.exit(1 if failures else 0)
