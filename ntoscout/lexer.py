"""A small, dependency-free C/C++ lexer that is good enough for porting analysis.

It does not try to understand C++. It answers three questions per file, keeping line numbers:
  * which preprocessor directives appear (with their line, after joining backslash continuations)
  * which identifiers are *called* (identifier followed by '(') or merely referenced
  * which string literals appear (for path / interface-name checks)
Comments are removed; string and char literals are blanked so their contents never look like calls.
"""
from __future__ import annotations

import re
from dataclasses import dataclass, field

_IDENT = re.compile(r"[A-Za-z_][A-Za-z0-9_]*")


@dataclass
class Directive:
    line: int
    name: str          # if, ifdef, ifndef, elif, else, endif, include, define, error, ...
    text: str          # rest of the directive


@dataclass
class Token:
    line: int
    col: int
    ident: str
    called: bool
    member: bool = False   # preceded by '.', '->' or '::' (method / qualified name, not a libc call)


@dataclass
class StringLit:
    line: int
    value: str


@dataclass
class LexedFile:
    directives: list = field(default_factory=list)
    tokens: list = field(default_factory=list)
    strings: list = field(default_factory=list)
    n_lines: int = 0


def lex(src: str) -> LexedFile:
    out = LexedFile()
    n = len(src)
    i = 0
    line = 1
    code = []            # code characters with comments/strings blanked, newlines kept
    at_line_start = True
    while i < n:
        c = src[i]
        if c == "\n":
            code.append("\n"); line += 1; i += 1; at_line_start = True
            continue
        if c in " \t\r\f\v":
            code.append(c); i += 1
            continue
        if c == "/" and i + 1 < n and src[i + 1] == "/":
            j = src.find("\n", i)
            j = n if j < 0 else j
            # a // comment may continue with backslash-newline; rare, ignore
            code.append(" " * (j - i)); i = j
            continue
        if c == "/" and i + 1 < n and src[i + 1] == "*":
            j = src.find("*/", i + 2)
            j = n if j < 0 else j + 2
            chunk = src[i:j]
            nl = chunk.count("\n")
            code.append("\n" * nl if nl else " ")
            line += nl; i = j
            continue
        if c == "#" and at_line_start:
            # preprocessor directive: read to end of logical line (join continuations, drop comments)
            start_line = line
            j = i + 1
            buf = []
            while j < n:
                ch = src[j]
                if ch == "\\" and j + 1 < n and src[j + 1] == "\n":
                    j += 2; line += 1; code.append("\n"); continue
                if ch == "\\" and j + 2 < n and src[j + 1] == "\r" and src[j + 2] == "\n":
                    j += 3; line += 1; code.append("\n"); continue
                if ch == "\n":
                    break
                if ch == "/" and j + 1 < n and src[j + 1] == "*":
                    k = src.find("*/", j + 2)
                    k = n if k < 0 else k + 2
                    nl = src[j:k].count("\n")
                    line += nl; code.append("\n" * nl); buf.append(" "); j = k; continue
                if ch == "/" and j + 1 < n and src[j + 1] == "/":
                    k = src.find("\n", j)
                    j = n if k < 0 else k
                    continue
                buf.append(ch); j += 1
            text = "".join(buf).strip()
            m = re.match(r"([A-Za-z_]+)\s*(.*)", text, re.S)
            if m:
                d = Directive(start_line, m.group(1), m.group(2).strip())
                out.directives.append(d)
                if d.name == "include":
                    pass
                elif d.name == "define":
                    # macro bodies can call functions too (e.g. #define WAIT() epoll_wait(...))
                    body = re.sub(r'"(?:\\.|[^"\\])*"', '""', d.text)
                    for mm in re.finditer(r"([A-Za-z_]\w*)\s*(\()?", body):
                        out.tokens.append(Token(start_line, 0, mm.group(1), bool(mm.group(2)) and mm.start() > 0))
                    for mm in re.finditer(r'"((?:\\.|[^"\\])*)"', d.text):
                        out.strings.append(StringLit(start_line, mm.group(1)))
            code.append(" ")
            i = j
            continue
        at_line_start = False
        if c == '"' or c == "'":
            # raw string R"delim( ... )delim"
            if c == '"' and i > 0 and src[i - 1] == "R" and (i < 2 or not (src[i - 2].isalnum() or src[i - 2] == "_")):
                m = re.match(r'"([^()\\\s]{0,16})\(', src[i:])
                if m:
                    end = src.find(")" + m.group(1) + '"', i)
                    end = n if end < 0 else end + len(m.group(1)) + 2
                    chunk = src[i:end]
                    nl = chunk.count("\n"); line += nl
                    code.append("\n" * nl if nl else " "); i = end
                    continue
            j = i + 1
            while j < n and src[j] != c:
                if src[j] == "\\":
                    j += 2; continue
                if src[j] == "\n":
                    break
                j += 1
            if c == '"':
                out.strings.append(StringLit(line, src[i + 1:j]))
            code.append(" "); i = j + 1
            continue
        if c.isalpha() or c == "_":
            m = _IDENT.match(src, i)
            word = m.group(0)
            j = m.end()
            k = j
            while k < n and src[k] in " \t":
                k += 1
            called = k < n and src[k] == "("
            b = len(code) - 1
            while b >= 0 and code[b] in " \t\n":
                b -= 1
            prev = code[b][-1:] if b >= 0 else ""
            prev2 = code[b - 1][-1:] if b >= 1 else ""
            member = prev == "." or (prev == ">" and prev2 == "-") or (prev == ":" and prev2 == ":")
            out.tokens.append(Token(line, 0, word, called, member))
            code.append(word); i = j
            continue
        code.append(c); i += 1
    out.n_lines = line
    return out
