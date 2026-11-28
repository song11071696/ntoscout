#!/usr/bin/env python3
"""Build ntoscout's QNX 8.0 API database from the public QNX SDP 8.0 C Library Reference.

Input : directory of saved reference pages (one HTML file per function page),
        fetched from https://www.qnx.com/developers/docs/8.0/com.qnx.doc.neutrino.lib_ref/
Output: JSON {symbol: {"headers": [...], "libs": [...], "page": "x/y.html", "classification": "..."}}
"""
import glob, html, json, os, re, sys

SOCK_URL = "https://www.qnx.com/developers/docs/8.0/com.qnx.doc.neutrino.io_sock/topic/socket_api.html"
BASE = "https://www.qnx.com/developers/docs/8.0/com.qnx.doc.neutrino.lib_ref/topic/"

def text(s):
    s = re.sub(r"<[^>]+>", " ", s)
    return html.unescape(re.sub(r"\s+", " ", s)).strip()

def parse(path):
    h = open(path, encoding="utf-8", errors="replace").read()
    i = h.find("Synopsis")
    if i < 0:
        return None
    body = text(h[i:i + 40000])
    syn_end = min([x for x in (body.find("Arguments:"), body.find("Library:"), body.find("Description:")) if x > 0] or [2000])
    syn = body[:syn_end]
    headers = sorted(set(re.findall(r"#include\s*<([^>]+)>", syn)))
    syms = set(re.findall(r"\b([A-Za-z_][A-Za-z0-9_]*)\s*\(", syn))
    syms -= {"Synopsis", "sizeof", "if", "while", "return", "void", "int"}
    libs = []
    j = body.find("Library:")
    if j >= 0:
        seg = body[j + 8:j + 800]
        d = seg.find("Description:")
        seg = seg[:d] if d > 0 else seg[:300]
        # "Library: libm ... libm-sve ..." -> ["m", "m-sve"]; first entry is the primary one
        for m in re.findall(r"(?<![\w-])lib([A-Za-z0-9_+]+(?:-[A-Za-z0-9_]+)*)", seg):
            if m not in libs and m not in ("rary", "raries"):
                libs.append(m)
    cls = ""
    k = body.find("Classification:")
    if k >= 0:
        cls = body[k + 15:k + 60].split("Safety")[0].strip()
    return headers, syms, libs, cls

def main(src, out):
    db = {}
    for p in sorted(glob.glob(os.path.join(src, "*.html"))):
        r = parse(p)
        if not r:
            continue
        headers, syms, libs, cls = r
        name = os.path.basename(p)[:-5]
        page = name.replace("_", "/", 1)
        # the page's own symbol (file name) always counts, e.g. macros / variables
        title_sym = page.split("/", 1)[1]
        for s in syms | ({title_sym} if re.match(r"^[A-Za-z_]\w*$", title_sym) else set()):
            e = db.setdefault(s, {"headers": [], "libs": [], "page": BASE + page + ".html", "classification": cls})
            e["headers"] = sorted(set(e["headers"]) | set(headers))
            e["libs"] = e["libs"] + [l for l in libs if l not in e["libs"]]
    # io-sock socket API (functions are listed, not paged, in the io-sock guide; all live in libsocket)
    sock = os.path.join(os.path.dirname(os.path.abspath(src.rstrip("/"))), "socket_api.html")
    if os.path.exists(sock):
        t = text(open(sock, encoding="utf-8").read())
        a, b = t.find("including (but not limited to)"), t.find("sysctlbynamefd() , sysctlnametomibfd()")
        for s in re.findall(r"\b([a-z_][a-z0-9_]*)\(\)", t[a:b]):
            if s in db:          # documented in the C Library Reference already: trust that page
                continue
            db[s] = {"headers": [], "libs": ["socket"], "page": SOCK_URL, "classification": "io-sock"}
    json.dump(db, open(out, "w"), indent=0, sort_keys=True)
    print(f"{len(db)} symbols -> {out}")

if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2])
