"""CLI for yoraito-reporting."""

from __future__ import annotations

import argparse
import base64 as _base64
import json
import sys
from pathlib import Path

from . import __version__


def main(argv=None):
    if argv is None:
        argv = sys.argv[1:]
    parser = argparse.ArgumentParser(prog="yoraito-reporting", description="Financial reporting")
    parser.add_argument("--version", action="version", version=__version__)
    sub = parser.add_subparsers(dest="cmd")

    # serve
    serve = sub.add_parser("serve", help="run daemon")
    serve.add_argument("--host", default="127.0.0.1")
    serve.add_argument("--port", type=int, default=17922)

    # verify
    sub.add_parser("verify", help="verify event log integrity")

    # ingest
    ing = sub.add_parser("ingest", help="ingest data from a JSON file")
    ing.add_argument("file", help="JSON file with rows (array of objects)")
    ing.add_argument("--dataset", default="report_cells", help="target dataset")
    ing.add_argument("--tenant", default="default")

    # query
    q = sub.add_parser("query", help="run ad-hoc SQL")
    q.add_argument("sql", help="SQL query")
    q.add_argument("--tenant", default="default")

    # kpi
    k = sub.add_parser("kpi", help="show a KPI definition")
    k.add_argument("code", help="KPI code")

    # report
    rep = sub.add_parser("report", help="generate a report")
    rep.add_argument("kind", choices=["mis", "executive_summary", "report_pack", "board_pack", "evidence"],
                     help="report kind")
    rep.add_argument("--input", help="input JSON file")
    rep.add_argument("--output", help="output file path")
    rep.add_argument("--title", default="Report")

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
    if args.cmd == "ingest":
        from .ingest import ingest_rows
        from .paths import snapshot_root
        from yoraito_core.storage import SnapshotStore
        rows = json.loads(Path(args.file).read_text())
        store = SnapshotStore(snapshot_root())
        ingest_rows(store, args.tenant, args.dataset, rows)
        print(f"ingested {len(rows)} rows into {args.dataset}")
        return 0
    if args.cmd == "query":
        from .paths import snapshot_root
        from yoraito_core.storage import SnapshotStore
        from .query import run_sql
        store = SnapshotStore(snapshot_root())
        rows = run_sql(store, args.tenant, args.sql)
        print(json.dumps(rows, indent=2, default=str))
        return 0
    if args.cmd == "kpi":
        from .kpi import default_kpis
        default_kpis()
        from .kpi import KPI_REGISTRY
        kpi = KPI_REGISTRY.get(args.code)
        if kpi is None:
            print(f"unknown kpi {args.code}")
            return 1
        print(json.dumps(kpi.to_dict(), indent=2))
        return 0
    if args.cmd == "report":
        return _run_report(args)
    parser.print_help()
    return 0


def _run_report(args):
    import json as _json
    from pathlib import Path as _P
    if args.kind == "mis":
        from .mis_builder import build_workbook
        rows = []
        if args.input:
            rows = _json.loads(_P(args.input).read_text())
        data = build_workbook(args.title, rows)
        out = args.output or "mis.xlsx"
        _P(out).write_bytes(data)
        print(f"wrote {out}")
        return 0
    if args.kind == "executive_summary":
        from .executive_summary import generate
        values = {}
        if args.input:
            values = _json.loads(_P(args.input).read_text())
        print(generate(values))
        return 0
    if args.kind == "report_pack":
        from .report_pack import build, to_markdown, to_json
        values = {}
        kpis = []
        if args.input:
            payload = _json.loads(_P(args.input).read_text())
            values = payload.get("values", payload)
            kpis = payload.get("kpis", [])
        pack = build(args.title, values, kpis=kpis)
        out = args.output or "report_pack.json"
        if out.endswith(".md"):
            _P(out).write_text(to_markdown(pack))
        else:
            _P(out).write_text(to_json(pack))
        print(f"wrote {out}")
        return 0
    if args.kind == "board_pack":
        from .board_pack import build_pdf
        lines = []
        if args.input:
            payload = _json.loads(_P(args.input).read_text())
            lines = payload.get("lines", [])
        data = build_pdf(args.title, lines)
        out = args.output or "board_pack.pdf"
        _P(out).write_bytes(data)
        print(f"wrote {out}")
        return 0
    if args.kind == "evidence":
        from .evidence_export import build_evidence_pack
        payload = {}
        if args.input:
            payload = _json.loads(_P(args.input).read_text())
        files = {}
        for name, b64 in (payload.get("files") or {}).items():
            files[name] = _base64.b64decode(b64)
        out = args.output or "evidence.zip"
        build_evidence_pack(args.title, "0.1.0", files, records=payload.get("records"),
                            meta=payload.get("meta"), output=out)
        print(f"wrote {out}")
        return 0
    return 0


if __name__ == "__main__":
    raise SystemExit(main())