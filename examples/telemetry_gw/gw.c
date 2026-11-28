/* telemetry_gw - a small Linux telemetry gateway, written the way Linux daemons usually are.
 * It is the demo input for ntoscout: it builds on Linux, and each Linux habit in it breaks on QNX OS 8.0.
 * Build on Linux:  cc -O2 -o gw gw.c
 */
#define _GNU_SOURCE
#include <errno.h>
#include <regex.h>
#include <sched.h>
#include <signal.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <unistd.h>
#include <arpa/inet.h>
#include <netinet/in.h>
#include <netinet/tcp.h>
#include <sys/socket.h>
#include <sys/epoll.h>
#include <sys/eventfd.h>
#include <sys/signalfd.h>
#include <sys/timerfd.h>
#include <sys/prctl.h>
#include <sys/sysinfo.h>

#define SAMPLE_PERIOD_NS 1000000L /* 1 kHz sensor poll */

static int g_stop_fd = -1;

static void on_sigterm(int sig) { (void)sig; uint64_t one = 1; write(g_stop_fd, &one, sizeof one); }

static void pin_to_cpu(int cpu)
{
    cpu_set_t set;
    CPU_ZERO(&set);
    CPU_SET(cpu, &set);
    if (sched_setaffinity(0, sizeof set, &set) != 0)
        perror("sched_setaffinity");
}

static int open_uplink(const char *host_ip, int port)
{
    int s = socket(AF_INET, SOCK_STREAM, 0);
    int one = 1;
    setsockopt(s, SOL_TCP, TCP_NODELAY, &one, sizeof one);
    struct sockaddr_in a = {0};
    a.sin_family = AF_INET;
    a.sin_port = htons(port);
    inet_pton(AF_INET, host_ip, &a.sin_addr);
    if (connect(s, (struct sockaddr *)&a, sizeof a) != 0) { close(s); return -1; }
    return s;
}

static int peer_is_root(int fd)
{
    struct ucred cr;
    socklen_t len = sizeof cr;
    if (getsockopt(fd, SOL_SOCKET, SO_PEERCRED, &cr, &len) != 0) return 0;
    return cr.uid == 0;
}

static void self_path(char *buf, size_t n)
{
    ssize_t r = readlink("/proc/self/exe", buf, n - 1);
    buf[r > 0 ? r : 0] = 0;
}

static long free_ram_kb(void)
{
    struct sysinfo si;
    sysinfo(&si);
    return (long)(si.freeram / 1024);
}

int main(int argc, char **argv)
{
    const char *uplink = argc > 1 ? argv[1] : "127.0.0.1";
    char exe[256];
    regex_t topic;

    prctl(PR_SET_NAME, "telemetry-gw", 0, 0, 0);
    pin_to_cpu(1);
    self_path(exe, sizeof exe);
    regcomp(&topic, "^veh/[0-9]+/imu$", REG_EXTENDED);

    struct sigaction sa = {0};
    sa.sa_handler = on_sigterm;
    sa.sa_flags = SA_RESTART;           /* rely on the kernel restarting read() */
    sigaction(SIGTERM, &sa, NULL);

    g_stop_fd = eventfd(0, EFD_NONBLOCK);

    sigset_t mask;
    sigemptyset(&mask);
    sigaddset(&mask, SIGHUP);
    sigprocmask(SIG_BLOCK, &mask, NULL);
    int hup_fd = signalfd(-1, &mask, SFD_NONBLOCK);

    int tfd = timerfd_create(CLOCK_MONOTONIC, TFD_NONBLOCK);
    struct itimerspec its = {{0, SAMPLE_PERIOD_NS}, {0, SAMPLE_PERIOD_NS}};
    timerfd_settime(tfd, 0, &its, NULL);

    int ep = epoll_create1(0);
    struct epoll_event ev = {.events = EPOLLIN};
    ev.data.fd = tfd;     epoll_ctl(ep, EPOLL_CTL_ADD, tfd, &ev);
    ev.data.fd = hup_fd;  epoll_ctl(ep, EPOLL_CTL_ADD, hup_fd, &ev);
    ev.data.fd = g_stop_fd; epoll_ctl(ep, EPOLL_CTL_ADD, g_stop_fd, &ev);

    int up = open_uplink(uplink, 7400);
    printf("%s up, %ld kB free, uplink %s root-peer=%d\n", exe, free_ram_kb(), uplink, up >= 0 && peer_is_root(up));

#if defined(__linux__)
    const char *cfg = "/etc/telemetry/gw.conf";
#elif defined(__APPLE__)
    const char *cfg = "/usr/local/etc/gw.conf";
#endif
    printf("config: %s\n", cfg);

    uint64_t samples = 0;
    for (;;) {
        struct epoll_event evs[8];
        int n = epoll_wait(ep, evs, 8, -1);
        for (int i = 0; i < n; i++) {
            uint64_t v;
            read(evs[i].data.fd, &v, sizeof v);
            if (evs[i].data.fd == g_stop_fd) goto out;
            if (evs[i].data.fd == tfd) samples += v;
        }
    }
out:
    printf("stopped after %llu samples\n", (unsigned long long)samples);
    regfree(&topic);
    return 0;
}
