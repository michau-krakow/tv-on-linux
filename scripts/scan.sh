#!/usr/bin/env bash
# DVB-T/T2 channel scan for Poland on the KOM1060 (Sony CXD2837ER = frontend1).
# Usage: ./scan-pl.sh [MHz ...]      e.g. ./scan-pl.sh 538 554 610 650
#   No args = whole UHF band ch21-48 (slow). With args = only your local muxes (fast).
# Env: A=adapter (0) F=frontend (1) OUT=dir (~/kom1060-test)
set -u
A=${A:-0}; F=${F:-1}; OUT=${OUT:-$HOME/kom1060-test}; mkdir -p "$OUT"; cd "$OUT"
if [ $# -gt 0 ]; then FREQS="$*"; else FREQS=$(for ch in $(seq 21 48); do echo $((306+8*ch)); done); fi

mk() { # $1 = DVBT2|DVBT, writes one entry per frequency
  for mhz in $FREQS; do
    printf '[%s-%s]\n\tDELIVERY_SYSTEM = %s\n\tFREQUENCY = %s\n\tBANDWIDTH_HZ = 8000000\n' "$mhz" "$1" "$1" $((mhz*1000000))
    [ "$1" = DVBT2 ] && printf '\tSTREAM_ID = 0\n'
    echo
  done
}
# dvbv5-scan drops duplicate frequencies inside one file, so T2 and T are separate passes.
mk DVBT2 > scan-t2.conf
mk DVBT  > scan-t.conf

echo "== Pass 1: DVB-T2 (MUX-1/2/3/6) on adapter$A frontend$F =="
dvbv5-scan -a "$A" -f "$F" -o ch-t2.conf scan-t2.conf 2>&1 | tee scan-t2.log
echo "== Pass 2: DVB-T (MUX-8 if still T) =="
dvbv5-scan -a "$A" -f "$F" -o ch-t.conf scan-t.conf 2>&1 | tee scan-t.log

cat ch-t2.conf ch-t.conf 2>/dev/null > channels.conf
echo; echo "== Locked frequencies =="
grep -hE 'Lock' scan-t2.log scan-t.log | sort -u | head -n 20
echo; echo "== Services: $(grep -c '^\[' channels.conf 2>/dev/null || echo 0) =="
awk '/^\[/{n=$0} /FREQUENCY/{print $3/1e6" MHz  "n}' channels.conf | sort -n | uniq
echo; echo "Verify: ./play.sh \"TVP1 HD\"   |  signal: dvbv5-zap -a $A -f $F -c channels.conf -m \"TVP1 HD\""
