#!/usr/bin/env python3
"""Read a transport stream on stdin and log every continuity gap and damaged (TEI) packet
with its wall-clock time.

Usage: dvbv5-zap -a 0 -f 1 -c channels.conf TVN -p -o - | ts-gap-watch.py gaps.log
"""
import sys, time
out = open(sys.argv[1], "w"); cc = {}; buf = b""; n = 0; t0 = time.time()
r = sys.stdin.buffer
while True:
    d = r.read(188 * 512)
    if not d: break
    now = time.time(); buf += d
    # resync on 0x47
    while len(buf) >= 188:
        if buf[0] != 0x47:
            i = buf.find(b"\x47", 1); buf = buf[i:] if i > 0 else b""; out.write(f"{now:.3f} SYNC\n"); continue
        p, buf = buf[:188], buf[188:]; n += 1
        pid = ((p[1] & 0x1f) << 8) | p[2]
        if p[1] & 0x80: out.write(f"{now:.3f} TEI pid={pid}\n"); continue
        afc = (p[3] >> 4) & 3
        if pid == 0x1fff or not afc & 1: continue
        c = p[3] & 15
        if pid in cc and c != (cc[pid] + 1) % 16 and c != cc[pid]:
            out.write(f"{now:.3f} CC pid={pid} lost={(c - cc[pid] - 1) % 16}\n"); out.flush()
        cc[pid] = c
out.write(f"END packets={n} secs={time.time()-t0:.0f}\n")
