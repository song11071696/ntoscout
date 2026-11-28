/* Signature stubs for a Linux syntax/arity check of examples/telemetry_gw_qnx only.
 * Prototypes follow the QNX SDP 8.0 C Library Reference; constant VALUES are placeholders, not QNX's.
 * The real header comes with QNX SDP 8.0. */
#pragma once
#include <stddef.h>
#include <stdint.h>
#include <signal.h>
#include <sys/types.h>
#include "siginfo.h"
struct _msg_info;
struct _pulse { uint16_t type; uint16_t subtype; int8_t code; uint8_t zero[3]; union sigval value; int32_t scoid; };
#define _PULSE_CODE_MINAVAIL 0
#define _NTO_SIDE_CHANNEL 0x40000000
#define _NTO_TCTL_RUNMASK 4
int ChannelCreate(unsigned flags);
int ConnectAttach(uint32_t reserved, pid_t pid, int chid, unsigned index, int flags);
int MsgReceivePulse(int chid, void *pulse, size_t bytes, struct _msg_info *info);
int MsgSendPulse(int coid, int priority, int code, long value);
int ThreadCtl(int cmd, void *data);
int getpeereid(int s, uid_t *euid, gid_t *egid);
