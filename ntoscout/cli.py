"""ntoscout command line."""
from __future__ import annotations

import argparse
import sys

from . import __version__
from . import report as RP
from .scanner import scan
from .scaffold import scaffold


def main(argv=None):
    ap = argparse.ArgumentParser(prog="ntoscout", description="Find Linux -> QNX OS 8.0 porting problems before the first qcc build.")
    ap.add_argument("--version", action="version", version=f"ntoscout {__version__}")
    sub = ap.add_subparsers(dest="cmd", required=True)
    s = sub.add_parser("scan", help="scan a C/C++ source tree")
    s.add_argument("path")
    s.add_argument("--format", choices=["text", "summary", "json", "sarif", "md"], default="text")
    s.add_argument("-o", "--output", help="write report to file")
    s.add_argument("--min-severity", choices=["error", "warning", "info"], default="info")
    s.add_argument("--exclude", action="append", default=[], help="regex on relative path (repeatable)")
    s.add_argument("--limit", type=int, default=60, help="max findings in text output (0 = all)")
    s.add_argument("--color", action="store_true")
    s.add_argument("-v", "--verbose", action="store_true", help="show documentation links")
    s.add_argument("--qnx7-migration", action="store_true",
                   help="also flag existing QNX branches that never check __QNX__ >= 800 (for 7.x -> 8.0 ports)")
    s.add_argument("--fail-on", choices=["error", "warning", "never"], default="never", help="exit 1 for CI gating")
    f = sub.add_parser("scaffold", help="write QNX 8.0 build files (qnx-ports layout) with the link plan")
    f.add_argument("path")
    f.add_argument("--out", help="output directory (default: <path>/qnx)")
    f.add_argument("--stack-size", type=int, help="main-thread stack size in bytes (-Wl,-z,stack-size=N)")
    e = sub.add_parser("explain", help="explain a rule, e.g. QNX030")
    e.add_argument("rule")
    a = ap.parse_args(argv)

    if a.cmd == "explain":
        print(RP.explain(a.rule.upper()))
        return 0
    rep = scan(a.path, exclude=getattr(a, "exclude", []), min_severity=getattr(a, "min_severity", "info"),
               qnx7_migration=getattr(a, "qnx7_migration", False))
    if a.cmd == "scaffold":
        for p in scaffold(a.path, rep, a.out, a.stack_size):
            print("wrote", p)
        return 0
    if a.format == "text":
        out = RP.text(rep, color=a.color, limit=None if a.limit == 0 else a.limit, verbose=a.verbose)
    elif a.format == "summary":
        out = RP.summary(rep, color=a.color)
    elif a.format == "json":
        out = RP.as_json(rep)
    elif a.format == "sarif":
        out = RP.sarif(rep)
    else:
        out = RP.markdown(rep)
    if a.output:
        with open(a.output, "w", encoding="utf-8") as fh:
            fh.write(out)
    else:
        print(out)
    c = rep.counts()
    if a.fail_on == "error" and c["error"]:
        return 1
    if a.fail_on == "warning" and (c["error"] or c["warning"]):
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
