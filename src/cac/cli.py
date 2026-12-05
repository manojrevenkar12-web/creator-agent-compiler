"""cac dev | bench | heldout | report | check | compile <campaign> | ask <campaign> <message>"""
from __future__ import annotations

import argparse
import json
import sys

from cac.paths import REPORTS


def _write(name: str, data: dict) -> None:
    REPORTS.mkdir(exist_ok=True)
    (REPORTS / name).write_text(json.dumps(data, indent=1, default=float) + "\n", encoding="utf-8")


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(prog="cac")
    sub = ap.add_subparsers(dest="cmd", required=True)
    sub.add_parser("dev")
    sub.add_parser("bench")
    h = sub.add_parser("heldout")
    h.add_argument("--confirm", action="store_true")
    sub.add_parser("report")
    sub.add_parser("check")
    cp = sub.add_parser("compile")
    cp.add_argument("campaign")
    a = sub.add_parser("ask")
    a.add_argument("campaign")
    a.add_argument("message")
    a.add_argument("--channel", default="dm")
    args = ap.parse_args(argv)

    if args.cmd == "dev":
        from cac.lab.study import run_split
        _write("dev.json", run_split("dev"))
    elif args.cmd == "bench":
        from cac.lab.study import config
        from cac.retrieve.bench import run
        _write("bench.json", run(config()))
    elif args.cmd == "heldout":
        from cac.lab import lock
        from cac.lab.study import run_split
        if lock.LOCK.exists():
            print("held-out has already run once; see docs/HELDOUT_LOG.md", file=sys.stderr)
            return 1
        if not args.confirm:
            print("held-out runs once. Re-run with --confirm after the claims in configs/evals.yml are final.", file=sys.stderr)
            return 1
        _write("heldout.json", run_split("heldout"))
        lock.write()
    elif args.cmd == "report":
        from cac.lab.report import render
        render()
    elif args.cmd == "check":
        from cac.lab.report import check
        return check()
    elif args.cmd == "compile":
        from cac.compiler.compile import compile_campaign
        from cac.lab.study import config
        from cac.spec import load
        ag = compile_campaign(load(args.campaign), config())
        rep = {k: v for k, v in ag.tune_report.items() if k != "grid"}
        print(json.dumps({"campaign": args.campaign, "task": ag.c.task, "tools": ag.c.tools, "rules": ag.c.rules, **rep}, indent=1))
    elif args.cmd == "ask":
        from cac.serve import handle_one
        print(json.dumps(handle_one(args.campaign, args.message, args.channel), indent=1))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
