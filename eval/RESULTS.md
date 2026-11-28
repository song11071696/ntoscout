# ntoscout evaluation: does it point at the code real QNX porters had to change?

## Ground truth
[qnx-ports](https://github.com/qnx-ports) keeps forks of open-source projects with the changes needed for QNX.
For each fork, `fetch_groundtruth.py` compares its QNX branch with the upstream project. **Ground truth** is the set of
upstream C/C++ files the port *modified* with added lines that mention QNX (`__QNX__`, `__QNXNTO__`, `QNX`, `nto`),
plus the hunk ranges of those edits. New files (whole new QNX backends) are not counted. This yields 27 projects,
118 files, 224 edit sites (`groundtruth.json`, commit SHAs included).

ntoscout scans the upstream source **at the merge-base commit**, i.e. the code as it was before anyone ported it.

## Protocol
* Projects were split once, at random (`split.json`, seed 2026): **dev** (13 projects with ground truth) and
  **test** (14 projects).
* Rules were written from the QNX 8.0 documentation and tuned on dev only.
* v0.3 was frozen and run on test once (`results_test_frozen_v0.3.json`).
* After that run I made three changes, so the v0.4 test numbers below are **not fully held-out**:
  a per-file cap on repeated findings (a mock-data directory in cpuinfo produced thousands of sysfs-path hits),
  the FreeBSD reference rule QNX053 (motivated by restbed in dev, but I had seen libuv's misses in test by then),
  and "possible branch" handling for #if chains with unknown macros.
* Baseline: `grep -rn -E "__linux__|__linux\b"` over the same tree, which is what most people do first.
* A ground-truth file counts as found if the tool reports anything in that file. An edit site counts as found if a
  finding is within 5 lines of the hunk.

## Results

| | test v0.3 (frozen, held-out) | test v0.4 | dev v0.4 | grep baseline (test) | grep baseline (dev) |
|---|---|---|---|---|---|
| files porters edited, found | **36/73 (49%)** | **38/73 (52%)** | 24/45 (53%) | 22/73 (30%) | 10/45 (22%) |
| edit sites within 5 lines | 19/142 (13%) | 22/142 (15%) | 21/82 (26%) | 17/142 (12%) | 8/82 (10%) |
| files flagged (review load) | 296 | 298 | 183 | 103 | 145 |
| lines scanned | 3.33 M | 3.33 M | 3.97 M | | |
| scan time (1 vCPU, pure Python) | 23 s | 24 s | 21 s | | |

Per project on test v0.4, ntoscout found more ground-truth files than grep in 8 projects, the same in 5, and fewer
in 1 (abseil-cpp: 1 vs 3).

### Link plan, checked against qnx-ports' own build files
For 4 test/dev projects, the qnx-ports `build-files` recipes add a QNX link library. In each case ntoscout's link plan
had flagged that library as missing from the upstream build files:

| project | qnx-ports build-files adds | ntoscout link plan said |
|---|---|---|
| pistache | `-lsocket` | `-lsocket` missing |
| restbed | `-lsocket` | `-lsocket` missing |
| libuv | `-lm -lsocket` + fsnotify | `-lm` and `-lfsnotify` missing (`-lsocket` already present) |
| lighttpd1.4 | fsnotify | `-lfsnotify` missing |

ntoscout also says `-lsocket` is missing for several CMake projects (grpc, abseil-cpp, protobuf) whose qnx-ports
recipes do not add it. Those projects probably find the library through their own CMake checks, which ntoscout does
not evaluate, so treat those as unverified.

## What this does and does not show
* About half of the files porters touched get flagged before any compile, against 30% for grep.
* Edit-site recall is low (15%). Many edits sit away from the problem: a `#define` at the top of the file for a
  symbol used 300 lines later, or a new QNX backend (SDL's audio/joystick, c-ares' resolver reload), which no static
  scan can predict.
* ntoscout flags about 3x as many files as grep. Most of the extra files are real Linux-only code that the porters
  either guarded out with build options or never compiled for QNX (tests, tools). The ground truth cannot tell those
  apart from noise.
* Nothing here was compiled with qcc. "Would have failed to build" is inferred from the QNX 8.0 documentation,
  not observed.

Reproduce: `python3 eval/run_eval.py test` (downloads the upstream tarballs at the pinned SHAs, needs network).
