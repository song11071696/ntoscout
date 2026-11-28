"""Porting rules: Linux habits that break, or behave differently, on QNX OS 8.0.

Every rule cites the QNX 8.0 documentation (or the qnx-ports change) it is based on. Symbol rules are
additionally cross-checked against the API database built from the QNX SDP 8.0 C Library Reference:
a rule that claims "missing on QNX" is suppressed if that symbol is documented for QNX 8.0
(see tests/test_rules_consistency.py).
"""
LIB = "https://www.qnx.com/developers/docs/8.0/com.qnx.doc.neutrino.lib_ref/topic/"
QPG = "https://www.qnx.com/developers/docs/qnxeverywhere/com.qnx.doc.qpg/topic/"
IOSOCK = "https://www.qnx.com/developers/docs/8.0/com.qnx.doc.neutrino.io_sock/topic/socket_api.html"
QNX_PORTS = "https://github.com/qnx-ports"

# ---------------------------------------------------------------------------------------------
# Linux-only APIs (called functions). severity "error" = will not compile/link on QNX 8.0.
# ---------------------------------------------------------------------------------------------
API_RULES = [
    dict(id="QNX001", symbols=["epoll_create", "epoll_create1", "epoll_ctl", "epoll_wait", "epoll_pwait", "epoll_pwait2"],
         title="epoll is Linux-only",
         why="QNX OS 8.0 has no epoll. The QNX porting guide lists epoll as a kernel feature to replace.",
         fix="Use poll()/select() (both in libc), or QNX-native ionotify() which delivers a pulse to your channel "
             "when an fd becomes ready. qnx-ports maintains an epoll emulation layer (github.com/qnx-ports/epoll).",
         docs=[QPG + "porting_Deep_analysis.html", LIB + "i/ionotify.html", LIB + "p/poll.html"]),
    dict(id="QNX002", symbols=["eventfd", "eventfd_read", "eventfd_write"],
         title="eventfd is Linux-only",
         why="eventfd is a Linux kernel object; the QNX porting guide calls it out as needing a shim.",
         fix="For thread/process wake-ups use a pulse (MsgSendPulse) on a channel, or a pipe() pair; "
             "or a small eventfd shim as described in the QNX porting guide.",
         docs=[QPG + "sysarch_Create_shim.html", LIB + "m/msgsendpulse.html", LIB + "p/pipe.html"]),
    dict(id="QNX003", symbols=["signalfd"],
         title="signalfd is Linux-only",
         why="QNX has no signalfd (porting guide: needs a shim).",
         fix="Block the signals and use sigwaitinfo() in a dedicated thread, or deliver events as pulses (SIGEV_PULSE).",
         docs=[QPG + "sysarch_Create_shim.html", LIB + "s/sigwaitinfo.html", LIB + "s/sigevent.html"]),
    dict(id="QNX004", symbols=["timerfd_create", "timerfd_settime", "timerfd_gettime"],
         title="timerfd is Linux-only",
         why="QNX has no timerfd (porting guide: needs a shim).",
         fix="Use timer_create() with a SIGEV_PULSE sigevent so expirations arrive as pulses on your channel "
             "(deterministic, priority-aware), or SIGEV_THREAD.",
         docs=[QPG + "sysarch_Create_shim.html", LIB + "t/timer_create.html", LIB + "s/sigevent.html"]),
    dict(id="QNX005", symbols=["sched_setaffinity", "sched_getaffinity", "pthread_setaffinity_np", "pthread_getaffinity_np",
                               "pthread_attr_setaffinity_np", "CPU_ZERO", "CPU_SET", "CPU_ISSET", "CPU_CLR", "CPU_COUNT"],
         title="Linux CPU-affinity API",
         why="QNX sets thread affinity with a runmask, not cpu_set_t / sched_setaffinity.",
         fix="ThreadCtl(_NTO_TCTL_RUNMASK, (void*)mask) for the calling thread, or "
             "_NTO_TCTL_RUNMASK_GET_AND_SET_INHERIT to also set the inherit mask for threads it creates.",
         docs=[LIB + "t/threadctl.html"]),
    dict(id="QNX006", symbols=["prctl"],
         title="prctl() is Linux-only",
         why="prctl does not exist on QNX.",
         fix="PR_SET_NAME -> pthread_setname_np(0, name). Privilege/capability options -> procmgr_ability().",
         docs=[LIB + "p/pthread_setname_np.html", LIB + "p/procmgr_ability.html"]),
    dict(id="QNX007", symbols=["sendfile", "splice", "vmsplice", "tee", "copy_file_range"],
         title="Linux zero-copy file APIs",
         why="Not in the QNX 8.0 C library or the io-sock socket API list.",
         fix="Fall back to a read()/write() loop (most projects already have one for macOS/BSD); for large "
             "transfers consider shared memory (shm_open + mmap).",
         docs=[IOSOCK, LIB + "s/shm_open.html"]),
    dict(id="QNX008", symbols=["memfd_create"],
         title="memfd_create() is Linux-only",
         why="Anonymous memory files are created differently on QNX.",
         fix="shm_open(SHM_ANON, O_RDWR | O_CREAT, 0600) gives an anonymous shared-memory object.",
         docs=[LIB + "s/shm_open.html"]),
    dict(id="QNX009", symbols=["sysinfo", "get_nprocs", "get_nprocs_conf"],
         title="glibc sysinfo/get_nprocs",
         why="sysinfo() and get_nprocs() are glibc extensions, not in the QNX 8.0 C library.",
         fix="CPU count: sysconf(_SC_NPROCESSORS_ONLN). Memory and CPU details: the system page (SYSPAGE_ENTRY).",
         docs=[LIB + "s/sysconf.html"]),
    dict(id="QNX010", symbols=["statfs", "fstatfs"],
         title="statfs() is Linux/BSD-specific",
         why="QNX 8.0 documents statvfs()/fstatvfs(), not statfs().",
         fix="Use statvfs()/fstatvfs() (POSIX).",
         docs=[LIB + "s/statvfs.html"]),
    dict(id="QNX011", symbols=["vfork"],
         title="vfork()",
         why="vfork() is not in the QNX 8.0 C library; the porting guide recommends spawn-style process creation.",
         fix="posix_spawn() (or QNX spawn()) - one call, no copy of the parent, safe in multithreaded programs.",
         docs=[QPG + "porting_Deep_analysis.html", LIB + "p/posix_spawn.html"]),
    dict(id="QNX012", symbols=["backtrace", "backtrace_symbols", "backtrace_symbols_fd"],
         title="glibc <execinfo.h> backtrace",
         why="backtrace()/backtrace_symbols() are glibc extensions; they are not in the QNX 8.0 C library.",
         fix="Guard it out on QNX (#ifndef __QNX__), or provide a no-op fallback.",
         docs=[LIB + "about.html"]),
    dict(id="QNX013", symbols=["getauxval"],
         title="getauxval() is glibc-specific",
         why="Not in the QNX 8.0 C library (commonly used for CPU feature detection on Linux/ARM).",
         fix="Read CPU features from the system page (SYSPAGE_ENTRY(cpuinfo)) or compile-time flags.",
         docs=[LIB + "about.html"]),
    dict(id="QNX014", symbols=["ioperm", "iopl"],
         title="x86 port-I/O permission calls",
         why="QNX grants I/O privileges per thread.",
         fix="ThreadCtl(_NTO_TCTL_IO, 0) (process needs the io ability), then in8()/out8() from <hw/inout.h>.",
         docs=[LIB + "t/threadctl.html"]),
    dict(id="QNX015", symbols=["clone", "unshare", "setns", "pivot_root", "personality", "ptrace"],
         title="Linux process/namespace system calls",
         why="No equivalent system calls on the QNX microkernel.",
         fix="Threads: pthread_create(). Processes: posix_spawn(). Debugging: the QNX procfs/debug interface.",
         docs=[LIB + "p/posix_spawn.html"]),
    dict(id="QNX016", symbols=["syscall"],
         title="raw syscall()",
         why="QNX kernel calls are not Linux syscall numbers; syscall(SYS_...) never ports.",
         fix="Replace each syscall(SYS_x) with the libc function (e.g. gettid() exists on QNX in <process.h>).",
         docs=[LIB + "about.html"]),
]

# Linux-only headers -> (rule id, replacement hint)
HEADER_RULES = {
    "sys/epoll.h": ("QNX001", "poll()/select() or ionotify()"),
    "sys/eventfd.h": ("QNX002", "pulse or pipe()"),
    "sys/signalfd.h": ("QNX003", "sigwaitinfo() thread or SIGEV_PULSE"),
    "sys/timerfd.h": ("QNX004", "timer_create() + SIGEV_PULSE"),
    "sys/prctl.h": ("QNX006", "pthread_setname_np() / procmgr_ability()"),
    "sys/sysinfo.h": ("QNX009", "sysconf() / syspage"),
    "sys/sendfile.h": ("QNX007", "read()/write() loop"),
    "sys/vfs.h": ("QNX010", "<sys/statvfs.h>"),
    "sys/statfs.h": ("QNX010", "<sys/statvfs.h>"),
    "execinfo.h": ("QNX012", "guard out or QNX backtrace library"),
    "sys/auxv.h": ("QNX013", "syspage cpuinfo"),
    "sys/io.h": ("QNX014", "<hw/inout.h> + ThreadCtl(_NTO_TCTL_IO)"),
    "sys/syscall.h": ("QNX016", "libc function"),
    "sys/personality.h": ("QNX015", "-"),
    "sys/fsuid.h": ("QNX020", "setuid()/seteuid()"),
    "sys/klog.h": ("QNX020", "slog2 (sys/slog2.h)"),
    "mntent.h": ("QNX020", "QNX has no /etc/mtab; enumerate mounts differently"),
    "features.h": ("QNX020", "glibc-internal header; usually removable"),
    "gnu/libc-version.h": ("QNX020", "glibc-only"),
    "linux/": ("QNX020", "Linux kernel UAPI header; QNX drivers are resource managers"),
    "asm/": ("QNX020", "Linux kernel UAPI header"),
}

# Identifiers (constants / types / struct names) that are Linux-only or behave differently on QNX.
IDENT_RULES = [
    dict(id="QNX030", symbols=["SA_RESTART"], severity="warning",
         title="SA_RESTART is not a QNX sigaction flag",
         why="The QNX 8.0 sigaction sa_flags list has SA_NOCLDSTOP, SA_NOCLDWAIT, SA_NODEFER, SA_ONSTACK, "
             "SA_RESETHAND and SA_SIGINFO - no SA_RESTART. Code that relies on automatic restart will see EINTR "
             "(asio and OpenTTD ports both had to special-case this).",
         fix="Handle EINTR explicitly around blocking calls; on QNX define the flag to 0 only after doing so.",
         docs=[LIB + "s/sigaction_struct.html"]),
    dict(id="QNX031", symbols=["SO_PEERCRED", "ucred"], severity="error",
         title="Linux peer-credential API (SO_PEERCRED / struct ucred)",
         why="QNX 8.0 networking (io-sock) is ported from FreeBSD, which has no SO_PEERCRED/struct ucred "
             "(the vsomeip QNX port switched to SCM_CREDS + struct sockcred).",
         fix="getpeereid() (in the io-sock API list) or SCM_CREDS ancillary data with struct sockcred.",
         docs=[IOSOCK]),
    dict(id="QNX032", symbols=["SOL_TCP"], severity="error",
         title="SOL_TCP is a Linux alias",
         why="FreeBSD-derived io-sock headers use IPPROTO_TCP as the TCP option level "
             "(the ntttcp QNX port had to #define SOL_TCP 6).",
         fix="Use IPPROTO_TCP (portable everywhere).",
         docs=[IOSOCK]),
    dict(id="QNX033", symbols=["IP_PKTINFO", "SO_BINDTODEVICE", "MSG_MORE", "TCP_CORK", "SO_PASSCRED", "IP_RECVERR"],
         severity="warning",
         title="Linux-specific socket option",
         why="io-sock follows FreeBSD socket options; these Linux options are not part of it "
             "(e.g. the vsomeip QNX 8.0 port replaced IP_PKTINFO with IP_RECVDSTADDR).",
         fix="IP_PKTINFO -> IP_RECVDSTADDR; TCP_CORK -> TCP_NOPUSH; MSG_MORE -> batch writes / TCP_NOPUSH; "
             "SO_BINDTODEVICE -> bind to the interface address.",
         docs=[IOSOCK]),
    dict(id="QNX034", symbols=["__QNXNTO__"], severity="info",
         title="Only __QNXNTO__ is tested",
         why="Ports in qnx-ports (SDL, c-ares) switched these checks to __QNX__ (= 800 on QNX OS 8.0), which also "
             "lets code tell 7.x from 8.0 (several ports use `__QNX__ >= 800`).",
         fix="Test defined(__QNX__) (and __QNX__ >= 800 for 8.0-only code).",
         docs=[QNX_PORTS]),
]

IDENT_RULES.append(
    dict(id="QNX035", symbols=["SCM_RIGHTS", "CMSG_SPACE", "CMSG_ALIGN"], severity="info",
         title="Ancillary data (SCM_* / CMSG_*) over io-sock",
         why="io-sock is FreeBSD-derived: control-message alignment and credential messages differ from Linux "
             "(the asio QNX port redefined CMSG_ALIGN/CMSG_SPACE; vsomeip moved to SCM_CREDS).",
         fix="Size control buffers with CMSG_SPACE() from the QNX headers and test fd/credential passing on target.",
         docs=[IOSOCK]))

# String-literal rules
STRING_RULES = [
    dict(id="QNX040", pattern=r"^/proc/self/exe$", severity="error",
         title="/proc/self/exe is a Linux symlink",
         why="On QNX the executable path is /proc/self/exefile, a text file, not a symlink - readlink() fails "
             "(SDL handles exactly this).",
         fix="On QNX read /proc/self/exefile as a file (or use _cmdname()).",
         docs=[LIB + "about.html"]),
    dict(id="QNX041", pattern=r"^/proc/(self/)?(maps|smaps|status|stat|meminfo|cpuinfo|loadavg|mounts|net/.*|sys/.*)$",
         severity="warning",
         title="Linux procfs file",
         why="These are Linux procfs text files; QNX's /proc does not provide them.",
         fix="CPU/memory: sysconf() and the system page (SYSPAGE_ENTRY); process info: QNX process-manager APIs.",
         docs=[LIB + "s/sysconf.html"]),
    dict(id="QNX042", pattern=r"^/sys/(class|devices|bus|fs|kernel)/", severity="warning",
         title="Linux sysfs path",
         why="QNX has no sysfs; devices are resource managers under /dev and configuration lives in the syspage.",
         fix="Query the driver's resource manager (devctl) or the system page.",
         docs=[QPG + "driver_Development.html"]),
    dict(id="QNX043", pattern=r"^lo$", severity="info",
         title="Loopback interface named \"lo\"",
         why="io-sock uses FreeBSD interface naming: the loopback is lo0 (the asio QNX port changed \"lo\" handling).",
         fix="Use \"lo0\" on QNX, or look the interface up with if_nameindex().",
         docs=[IOSOCK]),
]

# Functions that live outside libc on QNX 8.0, from the "Library:" line of the C Library Reference.
# (filled in from qnx80_api.json at runtime; these are the libraries we tell users about)
LINK_LIBS = {
    "socket": ("-lsocket", "Unlike glibc, QNX libc has no sockets: link libsocket (porting guide + C Library Reference)."),
    "regex": ("-lregex", "regcomp()/regexec() live in libregex on QNX."),
    "fsnotify": ("-lfsnotify", "inotify exists on QNX 8.0 but lives in libfsnotify."),
    "m": ("-lm", "Math functions are in libm."),
    "slog2": ("-lslog2", "QNX system logger."),
    "atomic": ("-latomic", ""),
    "cache": ("-lcache", ""),
    "traceparser": ("-ltraceparser", ""),
}
# byte-order helpers are usually macros/inlines; never treat them as a link requirement
LINK_IGNORE = {"htonl", "htons", "ntohl", "ntohs"}

ALL_IDS = {r["id"] for r in API_RULES + IDENT_RULES + STRING_RULES} | {"QNX020", "QNX050", "QNX051", "QNX052", "QNX053", "QNX060"}

EXTRA_RULE_DOCS = {
    "QNX020": dict(title="Linux-only header", why="Header is not part of QNX OS 8.0.", fix="See replacement hint.",
                   docs=[QPG + "porting_Deep_analysis.html"]),
    "QNX050": dict(title="Linux and QNX compile different code here",
                   why="This #if chain tests OS macros but never mentions QNX, so on QNX it silently falls into a "
                       "different branch than on Linux. This is the most common kind of edit in real qnx-ports patches.",
                   fix="Decide explicitly: add `|| defined(__QNX__)` to the branch QNX should share, or add a "
                       "`#elif defined(__QNX__)` branch.",
                   docs=[QNX_PORTS]),
    "QNX051": dict(title="QNX hits #error in this #if chain",
                   why="On QNX this chain reaches an #error branch: the build stops here.",
                   fix="Add a `defined(__QNX__)` case to the chain.", docs=[QNX_PORTS]),
    "QNX052": dict(title="QNX branch written before QNX OS 8.0",
                   why="This #if already has a QNX case but never checks the version (__QNX__ >= 800). QNX OS 8.0 "
                       "replaced io-pkt with io-sock and changed other APIs, so code written for QNX 7.x is a common "
                       "source of 8.0 breakage (several qnx-ports patches add `__QNX__ < 800` splits).",
                   fix="Re-check this branch against the QNX 8.0 migration guide; split with `__QNX__ >= 800` where behaviour differs.",
                   docs=["https://www.qnx.com/developers/docs/8.0/com.qnx.doc.qnxsdp.migration/topic/about.html"]),
    "QNX053": dict(title="FreeBSD takes a different branch than QNX",
                   why="QNX OS 8.0's networking stack (io-sock) is ported from FreeBSD, so socket-level code often "
                       "needs the BSD branch on QNX (restbed's and libuv's QNX ports join BSD branches).",
                   fix="If the BSD branch is about sockets/networking, add `|| defined(__QNX__)` to it; otherwise ignore.",
                   docs=[IOSOCK]),
    "QNX060": dict(title="Missing QNX link library",
                   why="These functions are not in QNX libc; without the library the link fails with undefined references.",
                   fix="Add the library for QNX builds, e.g. `if(QNX) target_link_libraries(<tgt> socket) endif()`.",
                   docs=[QPG + "port_Build_systems.html"]),
}
