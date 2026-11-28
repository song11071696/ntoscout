# ntoscout report - QNX OS 8.0 porting

`telemetry_gw`: 1 files, 135 lines, scanned in 0.01s.

**24 errors, 4 warnings, 0 info**

## Link plan

| library | needed for | in build files |
|---|---|---|
| `-lregex` | `regcomp`, `regfree` | **no - add it** |
| `-lsocket` | `connect`, `getsockopt`, `inet_pton`, `setsockopt`, `socket` | **no - add it** |

## Findings

| sev | rule | location | issue | fix |
|---|---|---|---|---|
| error | QNX001 | `gw.c:19` | <sys/epoll.h> does not exist on QNX OS 8.0. | Replace with: poll()/select() or ionotify(). |
| error | QNX002 | `gw.c:20` | <sys/eventfd.h> does not exist on QNX OS 8.0. | Replace with: pulse or pipe(). |
| error | QNX003 | `gw.c:21` | <sys/signalfd.h> does not exist on QNX OS 8.0. | Replace with: sigwaitinfo() thread or SIGEV_PULSE. |
| error | QNX004 | `gw.c:22` | <sys/timerfd.h> does not exist on QNX OS 8.0. | Replace with: timer_create() + SIGEV_PULSE. |
| error | QNX006 | `gw.c:23` | <sys/prctl.h> does not exist on QNX OS 8.0. | Replace with: pthread_setname_np() / procmgr_ability(). |
| error | QNX009 | `gw.c:24` | <sys/sysinfo.h> does not exist on QNX OS 8.0. | Replace with: sysconf() / syspage. |
| error | QNX005 | `gw.c:35` | CPU_ZERO() is not available on QNX OS 8.0. QNX sets thread affinity with a runmask, not cpu_set_t / sched_setaffinity. | ThreadCtl(_NTO_TCTL_RUNMASK, (void*)mask) for the calling thread, or _NTO_TCTL_RUNMASK_GET_AND_SET_INHERIT to also set the inherit mask for threads it creates. |
| error | QNX005 | `gw.c:36` | CPU_SET() is not available on QNX OS 8.0. QNX sets thread affinity with a runmask, not cpu_set_t / sched_setaffinity. | ThreadCtl(_NTO_TCTL_RUNMASK, (void*)mask) for the calling thread, or _NTO_TCTL_RUNMASK_GET_AND_SET_INHERIT to also set the inherit mask for threads it creates. |
| error | QNX005 | `gw.c:37` | sched_setaffinity() is not available on QNX OS 8.0. QNX sets thread affinity with a runmask, not cpu_set_t / sched_setaffinity. | ThreadCtl(_NTO_TCTL_RUNMASK, (void*)mask) for the calling thread, or _NTO_TCTL_RUNMASK_GET_AND_SET_INHERIT to also set the inherit mask for threads it creates. |
| error | QNX032 | `gw.c:45` | FreeBSD-derived io-sock headers use IPPROTO_TCP as the TCP option level (the ntttcp QNX port had to #define SOL_TCP 6). | Use IPPROTO_TCP (portable everywhere). |
| error | QNX031 | `gw.c:56` | QNX 8.0 networking (io-sock) is ported from FreeBSD, which has no SO_PEERCRED/struct ucred (the vsomeip QNX port switched to SCM_CREDS + struct sockcred). | getpeereid() (in the io-sock API list) or SCM_CREDS ancillary data with struct sockcred. |
| error | QNX031 | `gw.c:58` | QNX 8.0 networking (io-sock) is ported from FreeBSD, which has no SO_PEERCRED/struct ucred (the vsomeip QNX port switched to SCM_CREDS + struct sockcred). | getpeereid() (in the io-sock API list) or SCM_CREDS ancillary data with struct sockcred. |
| error | QNX040 | `gw.c:64` | On QNX the executable path is /proc/self/exefile, a text file, not a symlink - readlink() fails (SDL handles exactly this). | On QNX read /proc/self/exefile as a file (or use _cmdname()). |
| error | QNX009 | `gw.c:71` | sysinfo() is not available on QNX OS 8.0. sysinfo() and get_nprocs() are glibc extensions, not in the QNX 8.0 C library. | CPU count: sysconf(_SC_NPROCESSORS_ONLN). Memory and CPU details: the system page (SYSPAGE_ENTRY). |
| error | QNX006 | `gw.c:81` | prctl() is not available on QNX OS 8.0. prctl does not exist on QNX. | PR_SET_NAME -> pthread_setname_np(0, name). Privilege/capability options -> procmgr_ability(). |
| error | QNX002 | `gw.c:91` | eventfd() is not available on QNX OS 8.0. eventfd is a Linux kernel object; the QNX porting guide calls it out as needing a shim. | For thread/process wake-ups use a pulse (MsgSendPulse) on a channel, or a pipe() pair; or a small eventfd shim as described in the QNX porting guide. |
| error | QNX003 | `gw.c:97` | signalfd() is not available on QNX OS 8.0. QNX has no signalfd (porting guide: needs a shim). | Block the signals and use sigwaitinfo() in a dedicated thread, or deliver events as pulses (SIGEV_PULSE). |
| error | QNX004 | `gw.c:99` | timerfd_create() is not available on QNX OS 8.0. QNX has no timerfd (porting guide: needs a shim). | Use timer_create() with a SIGEV_PULSE sigevent so expirations arrive as pulses on your channel (deterministic, priority-aware), or SIGEV_THREAD. |
| error | QNX004 | `gw.c:101` | timerfd_settime() is not available on QNX OS 8.0. QNX has no timerfd (porting guide: needs a shim). | Use timer_create() with a SIGEV_PULSE sigevent so expirations arrive as pulses on your channel (deterministic, priority-aware), or SIGEV_THREAD. |
| error | QNX001 | `gw.c:103` | epoll_create1() is not available on QNX OS 8.0. QNX OS 8.0 has no epoll. The QNX porting guide lists epoll as a kernel feature to replace. | Use poll()/select() (both in libc), or QNX-native ionotify() which delivers a pulse to your channel when an fd becomes ready. qnx-ports maintains an epoll emula |
| error | QNX001 | `gw.c:105` | epoll_ctl() is not available on QNX OS 8.0. QNX OS 8.0 has no epoll. The QNX porting guide lists epoll as a kernel feature to replace. | Use poll()/select() (both in libc), or QNX-native ionotify() which delivers a pulse to your channel when an fd becomes ready. qnx-ports maintains an epoll emula |
| error | QNX001 | `gw.c:106` | epoll_ctl() is not available on QNX OS 8.0. QNX OS 8.0 has no epoll. The QNX porting guide lists epoll as a kernel feature to replace. | Use poll()/select() (both in libc), or QNX-native ionotify() which delivers a pulse to your channel when an fd becomes ready. qnx-ports maintains an epoll emula |
| error | QNX001 | `gw.c:107` | epoll_ctl() is not available on QNX OS 8.0. QNX OS 8.0 has no epoll. The QNX porting guide lists epoll as a kernel feature to replace. | Use poll()/select() (both in libc), or QNX-native ionotify() which delivers a pulse to your channel when an fd becomes ready. qnx-ports maintains an epoll emula |
| error | QNX001 | `gw.c:122` | epoll_wait() is not available on QNX OS 8.0. QNX OS 8.0 has no epoll. The QNX porting guide lists epoll as a kernel feature to replace. | Use poll()/select() (both in libc), or QNX-native ionotify() which delivers a pulse to your channel when an fd becomes ready. qnx-ports maintains an epoll emula |
| warning | QNX060 | `CMakeLists.txt:1` | regcomp, regfree need -lregex on QNX (regcomp()/regexec() live in libregex on QNX.) and no build file mentions it. | Add the library for QNX builds, e.g. `if(QNX) target_link_libraries(<tgt> regex) endif()`. |
| warning | QNX060 | `CMakeLists.txt:1` | connect, getsockopt, inet_pton, setsockopt, socket need -lsocket on QNX (Unlike glibc, QNX libc has no sockets: link libsocket (porting guide + C Library Reference).) and no build file mentions it. | Add the library for QNX builds, e.g. `if(QNX) target_link_libraries(<tgt> socket) endif()`. |
| warning | QNX030 | `gw.c:88` | The QNX 8.0 sigaction sa_flags list has SA_NOCLDSTOP, SA_NOCLDWAIT, SA_NODEFER, SA_ONSTACK, SA_RESETHAND and SA_SIGINFO - no SA_RESTART. Code that relies on automatic restart will see EINTR (asio and OpenTTD ports both h | Handle EINTR explicitly around blocking calls; on QNX define the flag to 0 only after doing so. |
| warning | QNX050 | `gw.c:112` | `#if defined(__linux__)`: Linux compiles the #if branch at line 112 (defined(__linux__)), QNX compiles nothing (no branch). | Decide explicitly: add `// defined(__QNX__)` to the branch QNX should share, or add a `#elif defined(__QNX__)` branch. |
