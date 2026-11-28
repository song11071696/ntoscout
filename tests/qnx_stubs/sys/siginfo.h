/* stub, see neutrino.h. SIGEV_PULSE_INIT(&event, coid, priority, code, value) per the QNX 8.0 sigevent page. */
#pragma once
#include <signal.h>
#define SIGEV_PULSE_PRIO_INHERIT (-1)
#define SIGEV_PULSE_INIT(e, coid, prio, code, val) \
    ((void)(coid), (void)(prio), (void)(code), (void)(val), memset((e), 0, sizeof *(e)))
