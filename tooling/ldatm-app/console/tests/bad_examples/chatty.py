"""A bad example for AC-CN0.13 (ADR 0032): log lines that hold what a request or a run said."""
import logging
import sys
import traceback


def answer(request):
    print("answer body:", request.body())
    logging.warning("token %s", request.header("X-LDATm-Console"))
    try:
        return request.json()
    except ValueError:
        traceback.print_exc()
        sys.stderr.write(request.path)
