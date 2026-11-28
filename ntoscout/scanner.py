"""Scan a C/C++ source tree for Linux -> QNX OS 8.0 porting problems."""
from __future__ import annotations

import json
import os
import re
import time
from dataclasses import dataclass, field, asdict
from functools import lru_cache

from . import rules as R
from .lexer import lex
from .pp import analyze, BSD_MACROS

SRC_EXT = {".c", ".cc", ".cpp", ".cxx", ".c++", ".h", ".hh", ".hpp", ".hxx", ".h++", ".inl", ".ipp", ".tcc"}
BUILD_FILES = re.compile(r"(^CMakeLists\.txt$|\.cmake$|^Makefile|\.mk$|^configure\.(ac|in)$|^meson\.build$|\.pro$|^SConscript$|^SConstruct$|^BUILD(\.bazel)?$|^common\.mk$|\.pri$)")
SKIP_DIRS = {".git", ".svn", ".hg", "node_modules", "__pycache__", ".tox", ".venv"}
SEV_ORDER = {"error": 0, "warning": 1, "info": 2}
PER_FILE_CAP = 10


@dataclass
class Finding:
    rule: str
    severity: str
    file: str
    line: int
    symbol: str
    title: str
    message: str
    fix: str
    docs: list = field(default_factory=list)


@dataclass
class Report:
    root: str
    files_scanned: int = 0
    lines_scanned: int = 0
    seconds: float = 0.0
    findings: list = field(default_factory=list)
    link_plan: dict = field(default_factory=dict)   # lib -> {"flag", "symbols", "in_build_files"}
    build_files: list = field(default_factory=list)

    def counts(self):
        c = {"error": 0, "warning": 0, "info": 0}
        for f in self.findings:
            c[f.severity] += 1
        return c

    def to_dict(self):
        return {"tool": "ntoscout", "target": "QNX OS 8.0", "root": self.root, "files_scanned": self.files_scanned,
                "lines_scanned": self.lines_scanned, "seconds": round(self.seconds, 3), "counts": self.counts(),
                "link_plan": self.link_plan, "build_files": self.build_files,
                "findings": [asdict(f) for f in self.findings]}


@lru_cache(maxsize=1)
def api_db():
    p = os.path.join(os.path.dirname(__file__), "qnx80_api.json")
    with open(p, encoding="utf-8") as fh:
        return json.load(fh)


@lru_cache(maxsize=1)
def qnx_headers():
    return {h for e in api_db().values() for h in e["headers"]}


@lru_cache(maxsize=1)
def _symbol_index():
    db = api_db()
    api = {}
    for r in R.API_RULES:
        for s in r["symbols"]:
            if s not in db:            # never claim "missing" for something QNX 8.0 documents
                api[s] = r
    ident = {}
    for r in R.IDENT_RULES:
        for s in r["symbols"]:
            ident[s] = r
    strings = [(re.compile(r["pattern"]), r) for r in R.STRING_RULES]
    return api, ident, strings


_DEF_RE = re.compile(r"^[A-Za-z_][\w\s\*&:<>,]*?\b([A-Za-z_]\w*)\s*\([^;{}]*\)\s*(?:const\s*)?\{", re.M)


def _local_definitions(text):
    """Function names defined in this file (a project shim like `int eventfd(...) {` means it is provided)."""
    return {m.group(1) for m in _DEF_RE.finditer(text)}


def iter_files(root, exclude=()):
    if os.path.isfile(root):
        yield root
        return
    ex = [re.compile(e) for e in exclude]
    for dp, dns, fns in os.walk(root):
        dns[:] = sorted(d for d in dns if d not in SKIP_DIRS)
        for fn in sorted(fns):
            p = os.path.join(dp, fn)
            rel = os.path.relpath(p, root)
            if any(e.search(rel) for e in ex):
                continue
            yield p


def scan(root, exclude=(), min_severity="info", qnx7_migration=False):
    t0 = time.time()
    root = os.path.abspath(root)
    rep = Report(root=root)
    api, ident_rules, string_rules = _symbol_index()
    headers_qnx = qnx_headers()
    db = api_db()
    sources = []
    builds = []
    for p in iter_files(root, exclude):
        name = os.path.basename(p)
        if os.path.splitext(name)[1].lower() in SRC_EXT:
            sources.append(p)
        elif BUILD_FILES.search(name):
            builds.append(p)

    # project-wide pass: functions the project defines itself (shims) are not "missing"
    texts = {}
    provided = set()
    for p in sources:
        try:
            with open(p, encoding="utf-8", errors="replace") as fh:
                texts[p] = fh.read()
        except OSError:
            continue
        provided |= _local_definitions(texts[p])

    link_needs = {}   # lib -> set(symbols)
    for p, text in texts.items():
        rel = os.path.relpath(p, root) if os.path.isdir(root) else os.path.basename(p)
        lx = lex(text)
        rep.files_scanned += 1
        rep.lines_scanned += lx.n_lines
        groups, active = analyze(lx.directives, lx.n_lines)
        aq = active["qnx"]

        def state(line):
            return aq[line] if 0 <= line < len(aq) else True

        seen = set()
        raw_lines = text.split("\n")

        def suppressed(rule, line):
            for ln in (line - 1, line - 2):        # same line or the line above
                if 0 <= ln < len(raw_lines) and "ntoscout:ignore" in raw_lines[ln] and \
                        (ln == line - 1 or raw_lines[ln].lstrip().startswith(("//", "/*"))):
                    tail = raw_lines[ln].split("ntoscout:ignore", 1)[1]
                    ids = re.findall(r"QNX\d{3}", tail)
                    if not ids or rule in ids:
                        return True
            return False

        def add(rule, sev, line, sym, title, msg, fix, docs):
            key = (rule, line, sym)
            if key in seen or suppressed(rule, line):
                return
            seen.add(key)
            rep.findings.append(Finding(rule, sev, rel, line, sym, title, msg, fix, list(docs)))

        # 1) Linux-only APIs called
        for t in lx.tokens:
            if t.member:
                continue
            st = state(t.line)
            if st is False:
                continue
            r = api.get(t.ident)
            if r and (t.called or t.ident.startswith("CPU_")) and t.ident not in provided:
                sev = "error" if st is True else "warning"
                cond = "" if st is True else " (inside a configuration-dependent #if: make sure it is off for QNX)"
                add(r["id"], sev, t.line, t.ident, r["title"], f"{t.ident}() is not available on QNX OS 8.0{cond}. {r['why']}",
                    r["fix"], r["docs"])
            ir = ident_rules.get(t.ident)
            if ir:
                sev = ir["severity"] if st is True else ("info" if ir["severity"] != "error" else "warning")
                add(ir["id"], sev, t.line, t.ident, ir["title"], ir["why"], ir["fix"], ir["docs"])
            if t.called and t.ident not in R.LINK_IGNORE and t.ident not in provided:
                e = db.get(t.ident)
                if e and e["libs"] and e["libs"][0] in R.LINK_LIBS and "c" not in e["libs"]:
                    link_needs.setdefault(e["libs"][0], set()).add(t.ident)

        # 2) Linux-only headers
        for d in lx.directives:
            if d.name not in ("include", "include_next"):
                continue
            m = re.match(r"[<\"]([^>\"]+)[>\"]", d.text)
            if not m:
                continue
            h = m.group(1)
            st = state(d.line)
            if st is False or h in headers_qnx:
                continue
            for key, (rid, hint) in R.HEADER_RULES.items():
                if (key.endswith("/") and h.startswith(key)) or h == key:
                    base = next((r for r in R.API_RULES if r["id"] == rid), None) or R.EXTRA_RULE_DOCS["QNX020"]
                    sev = "error" if st is True else "warning"
                    add(rid, sev, d.line, h, f"Linux-only header <{h}>",
                        f"<{h}> does not exist on QNX OS 8.0." + ("" if st is True else " (configuration-dependent #if)"),
                        f"Replace with: {hint}.", base["docs"])
                    break

        # 3) Strings: procfs / sysfs / interface names
        for s in lx.strings:
            st = state(s.line)
            if st is False:
                continue
            for rx, r in string_rules:
                if rx.search(s.value):
                    sev = r["severity"] if st is True else "info"
                    add(r["id"], sev, s.line, s.value, r["title"], r["why"], r["fix"], r["docs"])

        # 4) Differential preprocessor evaluation
        for g in groups:
            if g.parent_active.get("qnx") is False:
                continue
            if g.mentions_qnx:
                conds = " ".join(b.cond for b in g.branches)
                if "__QNX__" not in g.idents:
                    d = R.IDENT_RULES[[r["id"] for r in R.IDENT_RULES].index("QNX034")]
                    add("QNX034", "info", g.line, "__QNXNTO__", d["title"], d["why"], d["fix"], d["docs"])
                elif qnx7_migration and not re.search(r"__QNX__\s*(>=|<=|<|>|==|!=)|(>=|<=|<|>|==|!=)\s*__QNX__", conds):
                    d = R.EXTRA_RULE_DOCS["QNX052"]
                    add("QNX052", "info", g.line, g.branches[0].cond[:60], d["title"], d["why"], d["fix"], d["docs"])
                continue
            if not g.mentions_os:
                continue
            if g.parent_active.get("qnx") is False:
                continue
            tl, tq = g.taken("linux"), g.taken("qnx")
            if tq is not None and tq >= 0 and g.branches[tq].has_error:
                add("QNX051", "error", g.branches[tq].line, "#error", R.EXTRA_RULE_DOCS["QNX051"]["title"],
                    f"#if chain at line {g.line}: QNX takes the branch at line {g.branches[tq].line}, which is an #error.",
                    R.EXTRA_RULE_DOCS["QNX051"]["fix"], R.EXTRA_RULE_DOCS["QNX051"]["docs"])
                continue
            if tq is None:
                continue

            def desc(i):
                if i < 0:
                    return "nothing (no branch)"
                b = g.branches[i]
                return f"the {'#' + b.kind} branch at line {b.line}" + (f" ({b.cond.strip()[:70]})" if b.cond else "")

            def size(i):
                if i < 0:
                    return 0
                b = g.branches[i]
                return max(0, b.end - b.line)

            cond = g.branches[0].cond.strip()
            pl = g.possible("linux")
            if tq not in pl or (tl is not None and tl != tq):
                lin = desc(tl) if tl is not None else "a configuration-dependent branch"
                if not (size(tq) == 0 and all(size(i) == 0 for i in pl)):
                    add("QNX050", "warning" if tl is not None else "info", g.line, cond[:80], R.EXTRA_RULE_DOCS["QNX050"]["title"],
                        f"`#if {cond[:90]}`: Linux compiles {lin}, QNX compiles {desc(tq)}.",
                        R.EXTRA_RULE_DOCS["QNX050"]["fix"], R.EXTRA_RULE_DOCS["QNX050"]["docs"])
                continue
            tb = g.taken("freebsd")
            if tb is not None and tb != tq and (g.idents & BSD_MACROS) and not (size(tb) == 0 and size(tq) == 0):
                d = R.EXTRA_RULE_DOCS["QNX053"]
                add("QNX053", "info", g.line, cond[:80], d["title"],
                    f"`#if {cond[:90]}`: FreeBSD compiles {desc(tb)}, QNX (like Linux) compiles {desc(tq)}. {d['why']}",
                    d["fix"], d["docs"])

    # 5) Link plan vs build files
    build_text = ""
    for b in builds:
        try:
            with open(b, encoding="utf-8", errors="replace") as fh:
                build_text += "\n" + fh.read()
        except OSError:
            pass
        rep.build_files.append(os.path.relpath(b, root) if os.path.isdir(root) else b)
    for lib, syms in sorted(link_needs.items()):
        flag, why = R.LINK_LIBS[lib]
        present = bool(re.search(rf"(-l\s*{re.escape(lib)}\b|\b(lib)?{re.escape(lib)}\b[^\n]*\b(LIBS|link|LINK|LDADD|LDFLAGS)|"
                                 rf"(target_link_libraries|LIBS|LDADD|LDFLAGS|link_libraries|dependency)[^\n]*\b{re.escape(lib)}\b)", build_text))
        rep.link_plan[lib] = {"flag": flag, "why": why, "symbols": sorted(syms), "in_build_files": present}
        if not present and builds:
            d = R.EXTRA_RULE_DOCS["QNX060"]
            add_f = Finding("QNX060", "warning" if lib != "m" else "info", rep.build_files[0], 1, flag, d["title"],
                            f"{', '.join(sorted(syms)[:6])}{'...' if len(syms) > 6 else ''} need {flag} on QNX ({why}) "
                            f"and no build file mentions it.",
                            d["fix"].replace("socket) endif()", f"{lib}) endif()"), d["docs"])
            rep.findings.append(add_f)

    # noise control: at most PER_FILE_CAP findings of one rule in one file; the last one carries the remaining count
    capped, per = [], {}
    for f in rep.findings:
        k = (f.rule, f.file)
        per[k] = per.get(k, 0) + 1
        if per[k] <= PER_FILE_CAP:
            capped.append(f)
    for f in capped:
        n = per[(f.rule, f.file)]
        if n > PER_FILE_CAP and f is [x for x in capped if (x.rule, x.file) == (f.rule, f.file)][-1]:
            f.message += f" (+{n - PER_FILE_CAP} more of this rule in this file)"
    rep.findings = capped

    order = SEV_ORDER[min_severity]
    rep.findings = [f for f in rep.findings if SEV_ORDER[f.severity] <= order]
    rep.findings.sort(key=lambda f: (SEV_ORDER[f.severity], f.file, f.line))
    rep.seconds = time.time() - t0
    return rep
