#!/usr/bin/env bash
# KOM1060 / Astrometa DVB-T2 (RTL2832P + R828D + CXD2837ER) test for Poland.
# Usage: ./kom1060-test.sh [adapter] [frontend]   (defaults: 0 1)
# Needs: dvbv5-scan/dvbv5-zap (Debian/Ubuntu: dvb-tools; Fedora/Arch: v4l-utils), ffmpeg
set -u

A=${1:-0}; F=${2:-1}
OUT=${OUT:-$HOME/kom1060-test}; mkdir -p "$OUT"; cd "$OUT"

echo "== 1. Kernel drivers =="
uname -r
lsmod | grep -E 'rtl28xxu|rtl2832|cxd2841er|r820t' || echo "!! drivers not loaded"
ls /etc/modprobe.d/ 2>/dev/null | grep -i rtl && echo "!! check above file is not blacklisting dvb_usb_rtl28xxu"
sudo dmesg | grep -iE 'rtl28|cxd28|r828|r820|dvb' | tail -n 30

echo;
echo "== 2. Device nodes =="
ls -l /dev/dvb/adapter$A/ || { echo "!! no /dev/dvb/adapter$A"; exit 1; }

for fe in /dev/dvb/adapter$A/frontend*; do
  n=${fe##*frontend}; echo "-- frontend$n:"; dvb-fe-tool -a "$A" -f "$n" 2>&1 | head -n 4
done

echo;
echo "== 3. Building UHF scan table (ch 21-48, 470-694 MHz, DVB-T and DVB-T2) =="
: > pl-uhf.conf
for ch in $(seq 21 48); do
  f=$(( (306 + 8*ch) * 1000000 ))
  for sys in DVBT2 DVBT; do
    printf '[CH%s-%s]\n\tDELIVERY_SYSTEM = %s\n\tFREQUENCY = %s\n\tBANDWIDTH_HZ = 8000000\n' \
      "$ch" "$sys" "$sys" "$f" >> pl-uhf.conf
    [ "$sys" = DVBT2 ] && printf '\tSTREAM_ID = 0\n' >> pl-uhf.conf
    echo >> pl-uhf.conf
  done
done

echo; echo "== 4. Scanning on adapter$A frontend$F (takes several minutes) =="
dvbv5-scan -a "$A" -f "$F" -o channels.conf pl-uhf.conf 2>&1 | tee scan.log

echo; echo "Services found: $(grep -c '^\[' channels.conf 2>/dev/null || echo 0)"
grep '^\[' channels.conf 2>/dev/null | head -n 60

echo; echo "Next: ./play.sh \"TVP1 HD\"   (use a name from the list above)"
