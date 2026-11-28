"""Differential preprocessor evaluation: what does the compiler see on Linux vs on QNX 8.0?

Conditions are evaluated with three-valued logic. OS / compiler macros have known values for each
platform; every other macro (HAVE_EPOLL, USE_FOO, ...) is *unknown*, so a branch guarded only by a
feature macro is reported as "depends on configuration" instead of being guessed.
"""
from __future__ import annotations

import re
from dataclasses import dataclass, field

U = None  # unknown

# Macros whose value we know per platform. Anything listed for one platform and absent from the
# other platform's dict is *undefined* there.
_COMMON = {"__GNUC__": 12, "__ELF__": 1, "__STDC__": 1}
OS_MACROS = {
    "__linux__", "__linux", "linux", "__gnu_linux__", "__unix__", "__unix", "unix",
    "__APPLE__", "__MACH__", "_WIN32", "_WIN64", "WIN32", "_MSC_VER", "__MINGW32__", "__MINGW64__", "__CYGWIN__",
    "__FreeBSD__", "__NetBSD__", "__OpenBSD__", "__DragonFly__", "__sun", "__sun__", "__SVR4", "__svr4__",
    "__QNX__", "__QNXNTO__", "__ANDROID__", "ANDROID", "__HAIKU__", "_AIX", "__hpux", "__EMSCRIPTEN__",
    "__Fuchsia__", "__MVS__", "__OS2__", "__VXWORKS__", "__vxworks", "__ZEPHYR__", "__NuttX__", "__wasi__",
    "__GNU__", "__minix", "__INTEGRITY", "__SYMBIAN32__", "__NOVELL_LIBC__", "__bsdi__", "__OpenBSD",
    "__FreeBSD_kernel__", "__GLIBC__", "__UCLIBC__", "__BIONIC__", "__MUSL__", "BSD",
}
PLATFORMS = {
    "linux": dict(_COMMON, __linux__=1, __linux=1, linux=1, __gnu_linux__=1, __unix__=1, __unix=1, unix=1, __GLIBC__=2),
    # qcc (gcc_nto*) defines __QNX__ (800 for QNX OS 8.0) and __QNXNTO__, plus __unix__.
    "qnx": dict(_COMMON, __QNX__=800, __QNXNTO__=1, __unix__=1, __unix=1, unix=1),
    # reference platform: QNX OS 8.0's networking stack (io-sock) is ported from FreeBSD
    "freebsd": dict(_COMMON, __FreeBSD__=14, __unix__=1, __unix=1, unix=1, BSD=199506),
}
BSD_MACROS = {"__FreeBSD__", "__NetBSD__", "__OpenBSD__", "__DragonFly__", "BSD", "__FreeBSD_kernel__", "__bsdi__"}
QNX_MACROS = {"__QNX__", "__QNXNTO__"}
# Project-defined macros that clearly mean "building for Linux" (AZIOT_LINUX, OS_LINUX, PLATFORM_LINUX, ...):
# defined on Linux, not on QNX. Negative/disable spellings are left unknown.
LINUXISH = re.compile(r"(^|_)(GNU_)?LINUX(_|$)", re.I)
LINUXISH_EXCLUDE = re.compile(r"(^|_)(NO|NOT|DISABLE|WITHOUT|NON)(_|$)", re.I)


def linuxish(name):
    return bool(LINUXISH.search(name)) and not LINUXISH_EXCLUDE.search(name) and name not in OS_MACROS

_TOK = re.compile(r"\s*(?:(\d[\w.]*|'(?:\\.|[^'])')|([A-Za-z_]\w*)|(\|\||&&|==|!=|<=|>=|<<|>>|[!<>+\-*/%()?:~&|^,]))")


def _num(s):
    if s.startswith("'"):
        return ord(s[1]) if len(s) == 3 else U
    s = s.rstrip("uUlL")
    try:
        return int(s, 0) if not (len(s) > 1 and s[0] == "0" and s[1].isdigit()) else int(s, 8)
    except ValueError:
        return U


class _Parser:
    def __init__(self, text, env):
        self.toks = []
        pos = 0
        text = text.strip()
        while pos < len(text):
            m = _TOK.match(text, pos)
            if not m or m.end() == pos:
                break
            self.toks.append(m.group(1) and ("num", m.group(1)) or m.group(2) and ("id", m.group(2)) or ("op", m.group(3)))
            pos = m.end()
        self.ok = pos >= len(text.rstrip())
        self.i = 0
        self.env = env
        self.ids = set()

    def peek(self):
        return self.toks[self.i] if self.i < len(self.toks) else ("eof", "")

    def take(self):
        t = self.peek(); self.i += 1; return t

    def macro(self, name):
        self.ids.add(name)
        if name in self.env:
            return self.env[name]
        if name in OS_MACROS:
            return 0  # known-undefined on this platform -> 0 in #if
        if linuxish(name):
            return U if "__linux__" in self.env else 0
        if name in ("true",):
            return 1
        if name in ("false",):
            return 0
        return U

    def defined(self, name):
        self.ids.add(name)
        if name in self.env:
            return 1
        if name in OS_MACROS:
            return 0
        if linuxish(name):
            return 1 if "__linux__" in self.env else 0
        return U

    def primary(self):
        k, v = self.take()
        if k == "num":
            return _num(v)
        if k == "id":
            if v == "defined":
                if self.peek() == ("op", "("):
                    self.take(); _, name = self.take(); self.take()
                else:
                    _, name = self.take()
                return self.defined(name)
            if v in ("__has_include", "__has_include_next", "__has_attribute", "__has_builtin", "__has_feature",
                     "__has_cpp_attribute", "__has_extension", "__has_declspec_attribute") and self.peek() == ("op", "("):
                depth = 0
                while True:
                    k2, v2 = self.take()
                    if k2 == "eof":
                        break
                    if v2 == "(":
                        depth += 1
                    elif v2 == ")":
                        depth -= 1
                        if depth == 0:
                            break
                return U
            if self.peek() == ("op", "("):  # function-like macro in #if: unknown
                depth = 0
                while True:
                    k2, v2 = self.take()
                    if k2 == "eof":
                        break
                    if v2 == "(":
                        depth += 1
                    elif v2 == ")":
                        depth -= 1
                        if depth == 0:
                            break
                return U
            return self.macro(v)
        if v == "(":
            r = self.expr()
            self.take()
            return r
        if v == "!":
            x = self.unary_operand()
            return U if x is U else int(not x)
        if v == "-":
            x = self.unary_operand()
            return U if x is U else -x
        if v == "+":
            return self.unary_operand()
        if v == "~":
            x = self.unary_operand()
            return U if x is U else ~x
        return U

    def unary_operand(self):
        return self.primary()

    BIN = [("||",), ("&&",), ("|",), ("^",), ("&",), ("==", "!="), ("<", ">", "<=", ">="), ("<<", ">>"), ("+", "-"), ("*", "/", "%")]

    def binary(self, level):
        if level == len(self.BIN):
            return self.primary()
        left = self.binary(level + 1)
        while self.peek()[0] == "op" and self.peek()[1] in self.BIN[level]:
            op = self.take()[1]
            right = self.binary(level + 1)
            left = _apply(op, left, right)
        return left

    def expr(self):
        c = self.binary(0)
        if self.peek() == ("op", "?"):
            self.take()
            a = self.expr()
            self.take()  # ':'
            b = self.expr()
            if c is U:
                return a if a == b else U
            return a if c else b
        return c


def _apply(op, a, b):
    if op == "||":
        if a not in (U, 0) or b not in (U, 0):
            return 1
        return U if (a is U or b is U) else 0
    if op == "&&":
        if a == 0 or b == 0:
            return 0
        return U if (a is U or b is U) else 1
    if a is U or b is U:
        return U
    try:
        return {
            "|": lambda: a | b, "^": lambda: a ^ b, "&": lambda: a & b,
            "==": lambda: int(a == b), "!=": lambda: int(a != b), "<": lambda: int(a < b), ">": lambda: int(a > b),
            "<=": lambda: int(a <= b), ">=": lambda: int(a >= b), "<<": lambda: a << b, ">>": lambda: a >> b,
            "+": lambda: a + b, "-": lambda: a - b, "*": lambda: a * b,
            "/": lambda: a // b if b else U, "%": lambda: a % b if b else U,
        }[op]()
    except Exception:
        return U


def evaluate(cond: str, platform: str):
    """Return (value, identifiers): value is True/False/None(unknown)."""
    p = _Parser(cond, PLATFORMS[platform])
    try:
        v = p.expr()
    except Exception:
        v = U
    if not p.ok:
        v = U
    return (U if v is U else bool(v)), p.ids


@dataclass
class Branch:
    line: int
    kind: str           # if / elif / else
    cond: str
    val: dict = field(default_factory=dict)   # platform -> True/False/None
    has_error: bool = False
    end: int = 0         # last line of this branch body


@dataclass
class Group:
    line: int
    branches: list = field(default_factory=list)
    end: int = 0
    idents: set = field(default_factory=set)
    parent_active: dict = field(default_factory=dict)

    @property
    def mentions_os(self):
        return bool(self.idents & OS_MACROS) or any(linuxish(i) for i in self.idents)

    @property
    def mentions_qnx(self):
        return bool(self.idents & QNX_MACROS)

    def possible(self, platform):
        """set of branch indexes that may be compiled on platform (-1 = none), given unknown macros."""
        out = set()
        for i, b in enumerate(self.branches):
            v = b.val[platform]
            if v is True:
                out.add(i)
                return out
            if v is U:
                out.add(i)
        out.add(-1)
        return out

    def taken(self, platform):
        """index of branch compiled on platform, -1 if none, None if it depends on unknown macros."""
        for i, b in enumerate(self.branches):
            v = b.val[platform]
            if v is True:
                return i
            if v is U:
                return U
        return -1


def _cond_of(d):
    if d.name == "ifdef":
        return f"defined({d.text.split()[0] if d.text.split() else ''})"
    if d.name == "ifndef":
        return f"!defined({d.text.split()[0] if d.text.split() else ''})"
    return d.text


def analyze(directives, n_lines, platforms=("linux", "qnx", "freebsd")):
    """Return (groups, active) where active[platform] is a list indexed by line: True/False/None."""
    groups = []
    stack = []  # (group, active_before)
    # active ranges: we compute per-line state by events
    cur = {p: True for p in platforms}
    events = []  # (line, state dict) state applies from that line onward
    events.append((1, dict(cur)))
    for d in directives:
        if d.name in ("if", "ifdef", "ifndef"):
            g = Group(d.line, parent_active=dict(cur))
            b = Branch(d.line, "if", _cond_of(d))
            for p in platforms:
                v, ids = evaluate(b.cond, p)
                b.val[p] = v
                g.idents |= ids
            g.branches.append(b)
            stack.append(g)
            groups.append(g)
            cur = _branch_state(g, len(g.branches) - 1, platforms)
            events.append((d.line + 1, dict(cur)))
        elif d.name in ("elif", "elifdef", "elifndef", "else") and stack:
            g = stack[-1]
            g.branches[-1].end = d.line - 1
            cond = "1" if d.name == "else" else (f"defined({d.text})" if d.name == "elifdef" else
                                                  f"!defined({d.text})" if d.name == "elifndef" else d.text)
            b = Branch(d.line, "else" if d.name == "else" else "elif", "" if d.name == "else" else cond)
            for p in platforms:
                v, ids = evaluate(cond, p)
                b.val[p] = v
                g.idents |= ids
            g.branches.append(b)
            cur = _branch_state(g, len(g.branches) - 1, platforms)
            events.append((d.line + 1, dict(cur)))
        elif d.name == "endif" and stack:
            g = stack.pop()
            g.branches[-1].end = d.line - 1
            g.end = d.line
            cur = dict(g.parent_active)
            events.append((d.line + 1, dict(cur)))
        elif d.name == "error" and stack:
            stack[-1].branches[-1].has_error = True
    # expand events to per-line arrays
    active = {p: [True] * (n_lines + 2) for p in platforms}
    events.sort(key=lambda e: e[0])
    for idx, (ln, st) in enumerate(events):
        nxt = events[idx + 1][0] if idx + 1 < len(events) else n_lines + 2
        for p in platforms:
            v = st[p]
            for k in range(max(ln, 0), min(nxt, n_lines + 2)):
                active[p][k] = v
    return groups, active


def _branch_state(g, bi, platforms):
    st = {}
    for p in platforms:
        parent = g.parent_active[p]
        if parent is False:
            st[p] = False
            continue
        # branch bi is active iff all earlier branches false and this one true
        val = True
        for j in range(bi):
            v = g.branches[j].val[p]
            if v is True:
                val = False; break
            if v is U:
                val = U
        if val is not False:
            v = g.branches[bi].val[p]
            if v is False:
                val = False
            elif v is U:
                val = U
        if val is True and parent is U:
            val = U
        st[p] = val
    return st
