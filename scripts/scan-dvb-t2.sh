#!/usr/bin/env bash
# Scan every frequency in dvb-t2.conf (from make-fullband.sh) on the Sony frontend (adapter 0, frontend 1).
# Writes channels.conf in the current folder. Nothing is written if no service is found.
# Full band takes about 25 minutes with -T 2 (doubled timeouts).
set -x

dvbv5-scan -a 0 -f 1 -T 2 -o channels.conf dvb-t2.conf
