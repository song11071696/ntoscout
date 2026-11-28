# ntoscout

**Find Linux → QNX OS 8.0 porting problems before the first `qcc` build.**

ntoscout is a host tool (Linux, macOS, Windows; Python 3.8+, no dependencies). It reads a C/C++ source tree that
was written for Linux and lists what will break on **QNX OS 8.0**, with a QNX-native fix and a documentation link
for each problem. It also writes the QNX build files and the link libraries the code needs.

Category: **Developer Tooling & Host Tools**, QNX Global Hackathon 2026. Demo video (2 min, captions only): https://www.youtube.com/watch?v=AAk13iIxYk0

![ntoscout scanning a Linux telemetry gateway](docs/scan.png)

## Who it is for
An engineer moving a Linux component (a telemetry gateway, a robot driver node, a networking library) onto a QNX 8.0
target such as a Raspberry Pi 4/5 or QEMU. Today that port goes like this: build with `qcc`, read the first error,
fix it, rebuild. On a big tree each round takes minutes. Missing link libraries only show up at the end, and
behaviour differences like `SA_RESTART` never show up at compile time.

ntoscout gives you the whole list in seconds, before you install the SDP on the build machine.

```
$ ntoscout scan examples/telemetry_gw --format summary
ntoscout 0.4.0  telemetry_gw: 1 files, 135 lines, 0.01s

ERROR QNX001  epoll is Linux-only                            x6   gw.c:19, gw.c:103, gw.c:105 +3
              fix: Use poll()/select() (both in libc), or QNX-native ionotify() which delivers a pulse to your channel when
ERROR QNX004  timerfd is Linux-only                          x3   gw.c:22, gw.c:99, gw.c:101
              fix: Use timer_create() with a SIGEV_PULSE sigevent so expirations arrive as pulses on your channel (determin
ERROR QNX005  Linux CPU-affinity API                         x3   gw.c:35, gw.c:36, gw.c:37
              fix: ThreadCtl(_NTO_TCTL_RUNMASK, (void*)mask) for the calling thread, or _NTO_TCTL_RUNMASK_GET_AND_SET_INHER
...
WARN  QNX030  SA_RESTART is not a QNX sigaction flag         x1   gw.c:88
WARN  QNX050  Linux and QNX compile different code here      x1   gw.c:112
link plan: -lregex (ADD)  -lsocket (ADD)

24 errors  4 warnings  0 info
```

`examples/telemetry_gw_qnx/gw_qnx.c` is the same program after following those fixes. It uses QNX-native
mechanisms: one channel, timer expirations and signals delivered as **pulses**, a `ThreadCtl` runmask for CPU
pinning, and `getpeereid()` from io-sock. ntoscout reports 0 findings on it.

## Measured on real QNX ports
Ground truth comes from the files that [qnx-ports](https://github.com/qnx-ports) engineers actually changed to port
27 open-source projects (libuv, grpc, pistache, glog, vsomeip, SDL, asio, ...). ntoscout scanned each project's
upstream code from before the port. Rules were tuned on a dev split and then checked on held-out projects.

| held-out test set (14 projects, 3.3 M lines) | ntoscout | `grep __linux__` |
|---|---|---|
| files porters had to edit that were flagged | **49% frozen v0.3 / 52% v0.4** (38/73) | 30% (22/73) |
| edit sites within 5 lines | 15% (22/142) | 12% (17/142) |
| files flagged for review | 298 | 103 |
| scan time | 24 s for 3.3 M lines | |

The link plan named the library that the qnx-ports build recipes later added in all 4 projects where they add one
(pistache and restbed `-lsocket`, libuv `-lm`/`-lfsnotify`, lighttpd `-lfsnotify`).
About half the files is roughly what to expect from a tool that does not compile anything. Many porting edits are
new QNX code (a new audio backend, a resolver feature) or a `#define` placed far from the line that needed it, and no
static scan can predict those. Compared with grep it finds 1.7x as many of the files porters edited, but it also flags
more files. Full method, the weak numbers, and how to reproduce them: [eval/RESULTS.md](eval/RESULTS.md).

## Install and run
```bash
git clone https://github.com/song11071696/ntoscout && cd ntoscout
pip install .                # or run in place: python3 -m ntoscout ...
ntoscout scan /path/to/project                      # detailed text
ntoscout scan /path/to/project --format summary     # one line per problem type
ntoscout scan /path/to/project --format sarif -o ntoscout.sarif   # VS Code SARIF Viewer / GitHub code scanning
ntoscout scan /path/to/project --format md -o QNX-PORTING.md      # checklist for a PR or issue
ntoscout scan /path/to/project --fail-on error      # CI gate: exit 1 if anything would break on QNX
ntoscout scaffold /path/to/project                  # write qnx/ build files with the link plan
ntoscout explain QNX030                             # why and how to fix, with doc links
```
Other options: `--exclude REGEX` (e.g. `--exclude '^third_party/'`), `--min-severity`, `--qnx7-migration`
(also flag existing QNX branches that never check `__QNX__ >= 800`). To silence one finding, add the comment
`// ntoscout:ignore QNX0xx` on the same line or the line above.

### Building the generated output for QNX (QNX SDP 8.0)
`ntoscout scaffold` writes `qnx/` in the layout used by qnx-ports' `build-files`:
`Makefile` (recursive, `LIST=OS`), `common.mk`, `nto-aarch64-le/`, `nto-x86_64-o/`, and for CMake projects
`qnx800.toolchain.cmake` (`CMAKE_SYSTEM_NAME QNX`, `qcc`/`q++`, `gcc_nto<cpu>`).

> **Verification status:** the generated files and `gw_qnx.c` have not been through `qcc` yet; there was no SDP on the
> build host. `tools/stubcheck.sh` only checks `gw_qnx.c` for syntax and call arity against prototypes copied from the
> QNX 8.0 reference. It does not check types or constant values against the real headers.

* QNX version: **QNX OS 8.0** (QNX SDP 8.0, QNX Everywhere non-commercial license)
* Toolchain: `qcc`/`q++` from QNX SDP 8.0, targets `gcc_ntoaarch64le` and `gcc_ntox86_64`
* Target: Raspberry Pi 4/5 (aarch64le) or QEMU (x86_64 / aarch64)

```bash
source ~/qnx800/qnxsdp-env.sh
ntoscout scaffold examples/telemetry_gw_qnx
QNX_PROJECT_ROOT=$PWD/examples/telemetry_gw_qnx make -C examples/telemetry_gw_qnx/qnx install
# or directly:
qcc -Vgcc_ntoaarch64le -o gw_qnx examples/telemetry_gw_qnx/gw_qnx.c -lsocket -lregex
scp gw_qnx qnxuser@<target>:/data/home/qnxuser/ && ssh qnxuser@<target> ./gw_qnx
```

## How it works
1. **QNX 8.0 API database.** `tools/build_apidb.py` parses all 1,543 function pages of the public
   [QNX SDP 8.0 C Library Reference](https://www.qnx.com/developers/docs/8.0/com.qnx.doc.neutrino.lib_ref/topic/about.html)
   plus the [io-sock socket API list](https://www.qnx.com/developers/docs/8.0/com.qnx.doc.neutrino.io_sock/topic/socket_api.html)
   into `ntoscout/qnx80_api.json`: 2,187 symbols with their header and the library from the page's *Library:* line.
   This is how ntoscout knows that `inotify_init()` exists on QNX but needs `-lfsnotify`, and that `regcomp()` needs
   `-lregex`. Three of the 2,187 entries:
   ```json
   "inotify_init": {"headers": ["sys/inotify.h"], "libs": ["fsnotify"], "page": "\u2026/lib_ref/topic/i/inotify_init.html"}
   "regcomp": {"headers": ["regex.h"], "libs": ["regex"], "page": "\u2026/lib_ref/topic/r/regcomp.html"}
   "ThreadCtl": {"headers": ["sys/neutrino.h"], "libs": ["c"], "page": "\u2026/lib_ref/topic/t/threadctl.html"}
   ``` A test (`tests/test_rules_consistency.py`) checks that no rule calls a function "Linux-only" if QNX 8.0
   documents it.
2. **Differential preprocessor.** Every `#if` chain is evaluated twice, once with the macros gcc defines on Linux
   and once with what `qcc` defines for QNX 8.0 (`__QNX__=800`, `__QNXNTO__`, `__unix__`). Unknown project macros
   stay *unknown* (three-valued logic), so nothing is guessed. The result:
   * a Linux-only call inside `#ifdef __linux__` is not an error, because QNX never compiles it;
   * the same call under `#ifdef HAVE_EPOLL` is a warning ("make sure this is off for QNX");
   * an `#if` chain that sends QNX down a different branch than Linux, with no `__QNX__` anywhere, is flagged
     (QNX050). In the ground truth this was the most common kind of edit;
   * QNX falling into an `#error` branch is flagged (QNX051).
3. **FreeBSD reference.** QNX 8.0's io-sock network stack is ported from FreeBSD, so a third evaluation with
   FreeBSD macros flags chains where BSD takes a different branch than QNX (QNX053, info).
4. **Rules from the documentation and from real ports.** Each rule cites its source: QNX 8.0 docs, the QNX
   Linux Porting Guide, or the qnx-ports change that hit the same problem.

| rule | what | QNX-native fix |
|---|---|---|
| QNX001-004 | epoll, eventfd, signalfd, timerfd | `ionotify()` / pulses / `timer_create(SIGEV_PULSE)` / `sigwaitinfo()` |
| QNX005 | `sched_setaffinity`, `cpu_set_t` | `ThreadCtl(_NTO_TCTL_RUNMASK)` |
| QNX006 | `prctl` | `pthread_setname_np`, `procmgr_ability` |
| QNX007-016 | sendfile/splice, memfd, sysinfo, statfs, vfork, backtrace, getauxval, iopl, clone/ptrace, syscall | see `ntoscout explain` |
| QNX020 | Linux-only headers (`<linux/*>`, `<sys/epoll.h>`, ...) | |
| QNX030 | `SA_RESTART` (not a QNX 8.0 sigaction flag) | handle `EINTR` |
| QNX031-033, 035 | `SO_PEERCRED`/`ucred`, `SOL_TCP`, `IP_PKTINFO`/`TCP_CORK`/..., ancillary data | io-sock (FreeBSD) equivalents |
| QNX034 | only `__QNXNTO__` tested | test `__QNX__` (`>= 800` for 8.0) |
| QNX040-043 | `/proc/self/exe`, Linux procfs and sysfs paths, `"lo"` | `/proc/self/exefile`, syspage, `lo0` |
| QNX050-053 | Linux and QNX compile different code; `#error` on QNX; QNX 7.x-era branch; BSD branch | |
| QNX060 | library needed on QNX missing from build files | link plan / `scaffold` |

## Where the QNX connection is in the code
* `ntoscout/qnx80_api.json` and `tools/build_apidb.py`: QNX 8.0 C Library Reference → API/header/library database
* `ntoscout/pp.py`: `qcc` predefined macros for QNX 8.0 (`PLATFORMS["qnx"]`)
* `ntoscout/rules.py`: every rule with its QNX 8.0 documentation link
* `ntoscout/scaffold.py`: QNX recursive-make layout, `qnx800.toolchain.cmake`, `gcc_nto*` targets
* `examples/telemetry_gw_qnx/gw_qnx.c`: QNX-native port (channels, pulses, `ThreadCtl`, io-sock)
* `eval/`: comparison against the qnx-ports patches

## Limits
* **No QNX SDP in CI.** I built this on an aarch64 Linux machine. The QNX SDP 8.0 host tools are x86_64 and need a
  myQNX sign-in to download, so neither the generated build files nor `gw_qnx.c` have been compiled with `qcc` here.
  `tools/stubcheck.sh` only checks `gw_qnx.c` for syntax and call arity against prototype stubs copied from the
  QNX 8.0 reference. The Linux example does build and run with gcc.
* It does not replace the compiler. It is a lexer plus a preprocessor evaluator, not a C++ front end. It does not
  follow `#include`s, macros that expand to calls, or templates. It misses problems that only show up when a
  QNX header is actually parsed.
* "Missing on QNX" is limited to an explicit list of Linux APIs that the QNX 8.0 reference does not document. Other
  undocumented glibc extensions are not reported, so there are no false alarms from them, and also no coverage.
* Link-plan detection reads build files with patterns. It does not run CMake or autotools checks, so a library
  found via `find_library` may be reported missing.
* On the held-out projects it flags ~3x more files than grep, and edit-site recall is 15%. See eval/RESULTS.md.
* The FreeBSD reference rule and the cap on repeated findings were added after the first held-out run.

## Tests
```bash
pip install pytest && python3 -m pytest -q   # 27 tests: lexer, preprocessor, rules vs QNX docs, scanner, outputs, scaffold
./tools/stubcheck.sh
```

## License
Apache-2.0. QNX is a trademark of BlackBerry Ltd. ntoscout is an independent project and is not affiliated with
BlackBerry/QNX. The API database is derived from the public QNX documentation (function names, headers and
library names only).
