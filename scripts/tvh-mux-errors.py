#!/usr/bin/env python3
"""Count tuner errors per mux through TVHeadend: one free channel per mux,
streamed for SECONDS (default 60) each, with TVHeadend's input counters read
before and after. Run with nothing else watching TV (one tuner).

  te   transport errors: TS packets the demodulator flagged as damaged
  cc   continuity errors: TS packets missing in a stream
  unc  uncorrected blocks reported by the demodulator

Usage: tvh-mux-errors.py [SECONDS]   (needs TVHeadend API access on 127.0.0.1:9981)
"""
import json, subprocess, sys, time, urllib.parse, urllib.request

BASE = "http://127.0.0.1:9981/"
SECONDS = int(sys.argv[1]) if len(sys.argv) > 1 else 60
api = lambda p: json.load(urllib.request.urlopen(BASE + "api/" + p))

chans = {c["uuid"]: c["name"] for c in api("channel/grid?limit=500")["entries"]}
pick = {}
for s in api("mpegts/service/grid?limit=500")["entries"]:
    if s["channel"] and not s["encrypted"] and s["multiplex"] not in pick:
        pick[s["multiplex"]] = chans.get(s["channel"][0])


def tuner():
    for e in api("status/inputs")["entries"]:
        if e.get("subs"):
            return e


print(f"per {SECONDS} s:\nmux      channel          SNR dB  signal   te   cc  unc")
for mux, ch in sorted(pick.items()):
    url = BASE + "stream/channelname/" + urllib.parse.quote(ch) + "?profile=pass"
    p = subprocess.Popen(["curl", "-s", "-m", str(SECONDS + 4), "-o", "/dev/null", url])
    time.sleep(3)
    a = tuner()
    time.sleep(SECONDS)
    b = tuner()
    p.wait()
    if not a or not b:
        print(f"{mux:8} {ch[:15]:15} no tuner status (tuner busy?)")
        continue
    print(f"{mux:8} {ch[:15]:15} {b['snr'] / 1000:6.1f} {b['signal']:7} "
          f"{b['te'] - a['te']:4} {b['cc'] - a['cc']:4} {b['unc'] - a['unc']:4}", flush=True)
