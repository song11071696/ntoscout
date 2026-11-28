#!/bin/sh
# Syntax + call-arity check of the QNX example on a Linux host (no SDP): QNX-only headers are replaced by
# prototype stubs taken from the QNX 8.0 C Library Reference. This is NOT a QNX build; see README.
set -e
cd "$(dirname "$0")/.."
cc -std=gnu11 -Wall -Wextra -Werror -fsyntax-only -D_GNU_SOURCE -include string.h -Itests/qnx_stubs examples/telemetry_gw_qnx/gw_qnx.c
echo "gw_qnx.c: syntax/arity OK against QNX 8.0 prototype stubs"
