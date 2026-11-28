"""Render a scan Report as text, JSON, SARIF 2.1.0 or Markdown."""
from __future__ import annotations

import json
import os

from . import __version__
from . import rules as R

_COL = {"error": "\033[31m", "warning": "\033[33m", "info": "\033[36m", "dim": "\033[2m", "b": "\033[1m", "x": "\033[0m"}


def text(rep, color=False, limit=None, verbose=False):
    c = _COL if color else {k: "" for k in _COL}
    out = []
    cnt = rep.counts()
    out.append(f"{c['b']}ntoscout {__version__}{c['x']} - Linux -> QNX OS 8.0 porting scout")
    out.append(f"{c['dim']}{rep.root}: {rep.files_scanned} files, {rep.lines_scanned:,} lines in {rep.seconds:.2f}s{c['x']}")
    out.append("")
    shown = rep.findings if limit is None else rep.findings[:limit]
    for f in shown:
        out.append(f"{c[f.severity]}{f.severity.upper():7}{c['x']} {c['b']}{f.rule}{c['x']} {f.file}:{f.line}  {f.title}")
        out.append(f"        {f.message}")
        out.append(f"        {c['dim']}fix:{c['x']} {f.fix}")
        if verbose and f.docs:
            out.append(f"        {c['dim']}docs: {f.docs[0]}{c['x']}")
    if limit is not None and len(rep.findings) > limit:
        out.append(f"... {len(rep.findings) - limit} more (use --limit 0 or --format json)")
    if rep.link_plan:
        out.append("")
        out.append(f"{c['b']}QNX link plan{c['x']} (from the 'Library:' field of the QNX 8.0 C Library Reference)")
        for lib, v in rep.link_plan.items():
            mark = "ok " if v["in_build_files"] else "ADD"
            out.append(f"  [{mark}] {v['flag']:13} for {', '.join(v['symbols'][:5])}{' ...' if len(v['symbols']) > 5 else ''}")
    out.append("")
    out.append(f"{c['error']}{cnt['error']} errors{c['x']}  {c['warning']}{cnt['warning']} warnings{c['x']}  {c['info']}{cnt['info']} info{c['x']}")
    return "\n".join(out)


def summary(rep, color=False):
    """One line per rule: what is wrong, how often, where."""
    c = _COL if color else {k: "" for k in _COL}
    by = {}
    for f in rep.findings:
        by.setdefault((f.severity, f.rule), []).append(f)
    cnt = rep.counts()
    out = [f"{c['b']}ntoscout {__version__}{c['x']}  {os.path.basename(rep.root)}: {rep.files_scanned} files, "
           f"{rep.lines_scanned:,} lines, {rep.seconds:.2f}s", ""]
    for (sev, rule), fs in sorted(by.items(), key=lambda kv: (["error", "warning", "info"].index(kv[0][0]), -len(kv[1]))):
        main = next((f for f in fs if not f.title.startswith("Linux-only header")), fs[0])
        title = main.title
        locs = ", ".join(f"{f.file}:{f.line}" for f in fs[:3]) + (f" +{len(fs) - 3}" if len(fs) > 3 else "")
        out.append(f"{c[sev]}{dict(error='ERROR', warning='WARN', info='INFO')[sev]:6}{c['x']}{rule}  {title:<46.46} x{len(fs):<3} {c['dim']}{locs}{c['x']}")
        out.append(f"              {c['dim']}fix:{c['x']} {main.fix[:104]}")
    if rep.link_plan:
        out.append("")
        out.append("link plan: " + "  ".join(f"{v['flag']}{'' if v['in_build_files'] else ' (ADD)'}" for v in rep.link_plan.values()))
    out.append("")
    out.append(f"{c['error']}{cnt['error']} errors{c['x']}  {c['warning']}{cnt['warning']} warnings{c['x']}  {c['info']}{cnt['info']} info")
    return "\n".join(out)


def as_json(rep):
    return json.dumps(rep.to_dict(), indent=2)


def sarif(rep):
    rules = {}
    for f in rep.findings:
        if f.rule not in rules:
            rules[f.rule] = {"id": f.rule, "name": f.title, "shortDescription": {"text": f.title},
                             "fullDescription": {"text": f.message[:1000]}, "help": {"text": f.fix},
                             "helpUri": f.docs[0] if f.docs else "https://www.qnx.com/developers/docs/8.0/"}
    level = {"error": "error", "warning": "warning", "info": "note"}
    results = [{"ruleId": f.rule, "level": level[f.severity],
                "message": {"text": f"{f.message} Fix: {f.fix}"},
                "locations": [{"physicalLocation": {"artifactLocation": {"uri": f.file.replace(os.sep, "/")},
                                                    "region": {"startLine": max(1, f.line)}}}]} for f in rep.findings]
    doc = {"$schema": "https://json.schemastore.org/sarif-2.1.0.json", "version": "2.1.0",
           "runs": [{"tool": {"driver": {"name": "ntoscout", "version": __version__,
                                         "informationUri": "https://github.com/song11071696/ntoscout",
                                         "rules": list(rules.values())}},
                     "results": results}]}
    return json.dumps(doc, indent=2)


def markdown(rep, limit=200):
    cnt = rep.counts()
    out = [f"# ntoscout report - QNX OS 8.0 porting", "",
           f"`{os.path.basename(rep.root)}`: {rep.files_scanned} files, {rep.lines_scanned:,} lines, scanned in {rep.seconds:.2f}s.", "",
           f"**{cnt['error']} errors, {cnt['warning']} warnings, {cnt['info']} info**", ""]
    if rep.link_plan:
        out += ["## Link plan", "", "| library | needed for | in build files |", "|---|---|---|"]
        for lib, v in rep.link_plan.items():
            out.append(f"| `{v['flag']}` | {', '.join('`'+s+'`' for s in v['symbols'][:6])} | {'yes' if v['in_build_files'] else '**no - add it**'} |")
        out.append("")
    out += ["## Findings", "", "| sev | rule | location | issue | fix |", "|---|---|---|---|---|"]
    for f in rep.findings[:limit]:
        msg = f.message.replace("|", "\\|")
        out.append(f"| {f.severity} | {f.rule} | `{f.file}:{f.line}` | {msg[:220]} | {f.fix.replace('|', '/')[:160]} |")
    if len(rep.findings) > limit:
        out.append(f"\n_{len(rep.findings) - limit} more findings omitted._")
    return "\n".join(out) + "\n"


def explain(rule_id):
    for r in R.API_RULES + R.IDENT_RULES + R.STRING_RULES:
        if r["id"] == rule_id:
            sym = ", ".join(r.get("symbols", [])) or r.get("pattern", "")
            return f"{r['id']}: {r['title']}\n  matches: {sym}\n  why: {r['why']}\n  fix: {r['fix']}\n  docs: " + "\n        ".join(r["docs"])
    if rule_id in R.EXTRA_RULE_DOCS:
        r = R.EXTRA_RULE_DOCS[rule_id]
        return f"{rule_id}: {r['title']}\n  why: {r['why']}\n  fix: {r['fix']}\n  docs: " + "\n        ".join(r["docs"])
    return f"unknown rule {rule_id}"
