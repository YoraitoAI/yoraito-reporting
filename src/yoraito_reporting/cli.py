"""CLI for yoraito-reporting."""

from __future__ import annotations

import argparse
import sys

from . import __version__


def main(argv=None):
    if argv is None:
        argv = sys.argv[1:]
    parser = argparse.ArgumentParser(prog="yoraito-reporting", description="Financial reporting")
    parser.add_argument("--version", action="version", version=__version__)
    sub = parser.add_subparsers(dest="cmd")

    serve = sub.add_parser("serve", help="run daemon")
    serve.add_argument("--host", default="127.0.0.1")
    serve.add_argument("--port", type=int, default=17922)

    verify = sub.add_parser("verify", help="verify event log integrity")

    args = parser.parse_args(argv)
    if args.cmd == "serve":
        from .daemon import run
        run(host=args.host, port=args.port)
        return 0
    if args.cmd == "verify":
        from .events import EventLog
        from .paths import events_path
        ok, line = EventLog(events_path()).verify()
        print("intact" if ok else f"broken at line {line}")
        return 0 if ok else 1
    parser.print_help()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())