#!/usr/bin/env python3
"""Measure ntoscout against what real QNX porters changed (qnx-ports forks).

Ground truth, per project: upstream C/C++ files that the qnx-ports branch MODIFIED with added lines that mention
QNX (__QNX__, __QNXNTO__, "QNX", nto), and the hunks (old-file line ranges) of those edits.
We scan the upstream source at the merge-base commit (= before the port) and ask:
  * file recall  - of the files porters had to edit, how many does the tool point at?
  * hunk recall  - of the edit sites, how many have a finding within +-W lines?
  * review load  - how many locations does the tool ask a human to look at?
Baseline: `grep -n __linux__` (what most people do first).
"""
import json, os, re, subprocess, sys, tarfile, time, io, urllib.request

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, ".."))
from ntoscout.scanner import scan, SRC_EXT  # noqa: E402

SRC = re.compile(r"\.(c|cc|cpp|cxx|h|hh|hpp|hxx|inl)$")
QNX = re.compile(r"(?m)^\+.*(QNX|__QNXNTO__|\bnto\b)")
W = 5
CACHE = os.environ.get("EVAL_SRC", "/tmp/evsrc")


def truth_from_patches(entry):
    """Used once to derive groundtruth.json from the raw GitHub compare output of fetch_groundtruth.py."""
    files = {}
    for f in entry["files"]:
        if not (SRC.search(f["filename"]) and f["status"] == "modified"):
            continue
        hunks = []
        for h in re.split(r"(?m)^(?=@@)", f["patch"]):
            m = re.match(r"@@ -(\d+)(?:,(\d+))? ", h)
            if m and QNX.search(h):
                a, b = int(m.group(1)), int(m.group(2) or 1)
                hunks.append((a, a + max(b, 1) - 1))
        if hunks:
            files[f["filename"]] = hunks
    return files


def truth(entry):
    return {f: [tuple(h) for h in hs] for f, hs in entry["files"].items()}


def fetch(name, entry):
    d = os.path.join(CACHE, name)
    if os.path.isdir(d):
        return d
    url = f"https://codeload.github.com/{entry['upstream']}/tar.gz/{entry['base_sha']}"
    tmp = d + ".tgz"
    subprocess.run(["curl", "-sL", "--max-time", "600", "-o", tmp, url], check=True)
    os.makedirs(d, exist_ok=True)
    subprocess.run(["tar", "xzf", tmp, "-C", d, "--strip-components=1",
                    "--wildcards", "--no-anchored", "*.c", "*.cc", "*.cpp", "*.cxx", "*.h", "*.hh", "*.hpp", "*.hxx", "*.inl",
                    "*CMakeLists.txt", "*.cmake", "*Makefile*", "*.mk", "*configure.ac", "*meson.build"], check=False)
    os.remove(tmp)
    return d


def grep_baseline(root):
    hits = []
    r = subprocess.run(["grep", "-rnI", "--include=*.[ch]", "--include=*.cc", "--include=*.cpp", "--include=*.cxx",
                        "--include=*.hh", "--include=*.hpp", "--include=*.hxx", "--include=*.inl", "-E", r"__linux__|__linux\b", root],
                       capture_output=True, text=True)
    for line in r.stdout.splitlines():
        p, ln, _ = line.split(":", 2)
        hits.append((os.path.relpath(p, root), int(ln)))
    return hits


def score(locs, gt):
    by = {}
    for f, ln in locs:
        by.setdefault(f, []).append(ln)
    fh = sum(1 for f in gt if f in by)
    nh = sum(len(h) for h in gt.values())
    hh = sum(1 for f, hs in gt.items() for a, b in hs if any(a - W <= ln <= b + W for ln in by.get(f, [])))
    flagged_files = len(by)
    return dict(files_hit=fh, files=len(gt), hunks_hit=hh, hunks=nh, locations=len(locs), flagged_files=flagged_files,
                flagged_files_in_truth=sum(1 for f in by if f in gt))


def main(which, qnx7=False):
    gt_all = json.load(open(os.path.join(HERE, "groundtruth.json")))
    split = json.load(open(os.path.join(HERE, "split.json")))
    names = [n for n in (split[which] if which in split else which.split(",")) if n in gt_all]
    rows = []
    for n in names:
        gt = truth(gt_all[n])
        root = fetch(n, gt_all[n])
        gt = {f: h for f, h in gt.items() if os.path.exists(os.path.join(root, f))}
        if not gt:
            continue
        t = time.time()
        rep = scan(root, qnx7_migration=qnx7)
        secs = time.time() - t
        tool = [(f.file, f.line) for f in rep.findings if f.rule != "QNX060"]
        tool_ew = [(f.file, f.line) for f in rep.findings if f.severity in ("error", "warning") and f.rule != "QNX060"]
        base = grep_baseline(root)
        rows.append(dict(project=n, upstream=gt_all[n]["upstream"], base=gt_all[n]["base_sha"][:10],
                         files_scanned=rep.files_scanned, lines=rep.lines_scanned, seconds=round(secs, 2),
                         tool=score(tool, gt), tool_ew=score(tool_ew, gt), grep=score(base, gt),
                         link_plan={k: v["in_build_files"] for k, v in rep.link_plan.items()},
                         rules=sorted({f.rule for f in rep.findings})))
        r = rows[-1]
        print(f"{n:16} files {r['tool']['files_hit']}/{r['tool']['files']}  hunks {r['tool']['hunks_hit']}/{r['tool']['hunks']} "
              f"locs {r['tool']['locations']:5} | grep files {r['grep']['files_hit']}/{r['grep']['files']} hunks {r['grep']['hunks_hit']}/{r['grep']['hunks']} locs {r['grep']['locations']:5} | {r['lines']:,} lines {secs:.1f}s", flush=True)
    json.dump(rows, open(os.path.join(HERE, f"results_{which.replace(',', '_')}.json"), "w"), indent=1)
    tot = lambda k, m: sum(r[k][m] for r in rows)
    for k in ("tool", "tool_ew", "grep"):
        print(f"TOTAL {k:8} files {tot(k,'files_hit')}/{tot(k,'files')} ({100*tot(k,'files_hit')/max(1,tot(k,'files')):.0f}%)  "
              f"hunks {tot(k,'hunks_hit')}/{tot(k,'hunks')} ({100*tot(k,'hunks_hit')/max(1,tot(k,'hunks')):.0f}%)  locations {tot(k,'locations')}")


if __name__ == "__main__":
    main(sys.argv[1] if len(sys.argv) > 1 else "test", qnx7="--qnx7-migration" in sys.argv)
