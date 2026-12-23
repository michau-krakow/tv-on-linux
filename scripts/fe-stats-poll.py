#!/usr/bin/env python3
"""Poll the tuner's statistics read-only, the way TVHeadend does, and log each poll time.
Use next to dvbv5-zap to test whether statistics reads lose packets (see docs/06).

Usage: fe-stats-poll.py full|status INTERVAL_S LOGFILE   (full = SNR, signal, error counters; status = lock only)
"""
import fcntl, os, struct, sys, time, ctypes
mode, interval, log = sys.argv[1], float(sys.argv[2]), open(sys.argv[3], "w")
FE_READ_STATUS, FE_GET_PROPERTY = 0x80046f45, 0x80106f53
fd = os.open("/dev/dvb/adapter0/frontend1", os.O_RDONLY | os.O_NONBLOCK)
CMDS = list(range(62, 70))                       # DTV_STAT_SIGNAL_STRENGTH .. DTV_STAT_TOTAL_BLOCK_COUNT
PSZ = 76                                         # sizeof(struct dtv_property), packed
props = ctypes.create_string_buffer(PSZ * len(CMDS))
for i, c in enumerate(CMDS):
    struct.pack_into("<I", props, i * PSZ, c)
dp = struct.pack("<IxxxxQ", len(CMDS), ctypes.addressof(props))
while True:
    t = time.time()
    st = struct.unpack("<I", fcntl.ioctl(fd, FE_READ_STATUS, b"\0" * 4))[0]
    extra = ""
    if mode == "full":
        fcntl.ioctl(fd, FE_GET_PROPERTY, dp)
        cnr = props.raw[1 * PSZ + 16:1 * PSZ + 16 + 37]   # DTV_STAT_CNR: len, then scale+value
        n, scale, val = cnr[0], cnr[1], struct.unpack("<q", cnr[2:10])[0]
        extra = f" cnr_scale={scale} cnr={val}"
    log.write(f"{t:.3f} status=0x{st:02x}{extra}\n"); log.flush()
    time.sleep(max(0, interval - (time.time() - t)))
