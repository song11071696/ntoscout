#!/usr/bin/env python3
"""Collect ground truth: files that qnx-ports engineers changed to port each upstream project to QNX.
For each qnx-ports fork: find its upstream parent, pick the QNX branch, compare merge-base...branch."""
import json, os, sys, urllib.request
API = "https://api.github.com"
def get(path):
    req = urllib.request.Request(API + path, headers={"Accept": "application/vnd.github+json", "User-Agent": "ntoscout-eval"})
    with urllib.request.urlopen(req, timeout=60) as r:
        return json.load(r)
REPOS = sys.argv[1:]
out = {}
if os.path.exists("groundtruth.json"):
    out = json.load(open("groundtruth.json"))
for name in REPOS:
    if name in out: continue
    try:
        info = get(f"/repos/qnx-ports/{name}")
        parent = info.get("parent", {}).get("full_name")
        if not parent:
            print(name, "not a fork"); continue
        pdef = info["parent"]["default_branch"]
        branches = [b["name"] for b in get(f"/repos/qnx-ports/{name}/branches?per_page=100")]
        qb = [b for b in branches if "qnx" in b.lower()]
        cand = ([info["default_branch"]] if "qnx" in info["default_branch"].lower() else []) + qb + [info["default_branch"]]
        best = None
        for br in dict.fromkeys(cand):
            c = get(f"/repos/{parent}/compare/{pdef}...qnx-ports:{br}")
            n = c.get("ahead_by", 0)
            if n and (best is None or len(c.get("files", [])) > len(best[1].get("files", []))):
                best = (br, c)
            if best and len(cand) > 3: break
        if not best:
            print(name, "no qnx commits"); continue
        br, c = best
        files = [{"filename": f["filename"], "status": f["status"], "additions": f["additions"], "deletions": f["deletions"], "patch": f.get("patch", "")[:20000]} for f in c.get("files", [])]
        out[name] = {"parent": parent, "branch": br, "base_sha": c["merge_base_commit"]["sha"], "ahead_by": c["ahead_by"],
                     "commits": [x["commit"]["message"].split("\n")[0] for x in c.get("commits", [])][:60], "files": files}
        print(name, parent, br, "ahead", c["ahead_by"], "files", len(files))
    except Exception as e:
        print(name, "ERR", e)
    json.dump(out, open("groundtruth.json", "w"), indent=1)
