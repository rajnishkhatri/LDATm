"""A bad example for FF-32.17 (ADR 0032): limits written out again, away from limits.py."""
import subprocess

MAX_STREAMS = 8


def pair(items):
    wait = 3600
    subprocess.run(["true"], timeout=5)
    poll = 0.5
    return items[:2], wait, poll
