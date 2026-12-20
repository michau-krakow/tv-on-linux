#!/usr/bin/env bash
# Quick check of the KOM1060 / Astrometa DVB-T2 stick (RTL2832P + R828D + CXD2837ER).
# Checks the USB device, kernel drivers and DVB frontends. Does not scan.
# Usage: ./kom1060-test.sh [adapter]   (default 0)
set -u
A=${1:-0}

echo "== 1. USB device =="
lsusb | grep -i 15f4:0131 || echo "!! stick 15f4:0131 not found (other DVB sticks: check lsusb yourself)"

echo; echo "== 2. Kernel drivers =="
uname -r
lsmod | grep -E '^(dvb_usb_rtl28xxu|rtl2832|cxd2841er|r820t) ' || echo "!! drivers not loaded"
grep -ls 'blacklist.*dvb_usb_rtl28xxu' /etc/modprobe.d/* && echo "!! the file above blacklists dvb_usb_rtl28xxu"
{ dmesg 2>/dev/null || sudo -n dmesg 2>/dev/null; } | grep -iE 'rtl28|cxd28|r828|r820|dvb' | tail -n 15 \
  || echo "(kernel log not readable; run: sudo dmesg | grep -iE 'rtl28|cxd28|r82|dvb')"

echo; echo "== 3. Device nodes =="
ls -l /dev/dvb/adapter$A/ || { echo "!! no /dev/dvb/adapter$A"; exit 1; }
id -nG | grep -qw video || echo "!! $USER is not in group video: sudo usermod -aG video $USER"

echo; echo "== 4. Frontends =="
for fe in /dev/dvb/adapter$A/frontend*; do
  n=${fe##*frontend}
  echo "-- frontend$n: $(dvb-fe-tool -a "$A" -f "$n" 2>&1 | head -n 1)"
  dvb-fe-tool -a "$A" -f "$n" 2>&1 | sed -n '/Supported delivery/,/Frequency range/p' | grep -v Frequency
done

echo; echo "Use the frontend that lists DVBT2 (frontend1 on this stick)."
echo "Next: make-fullband.sh, then scan-dvb-t2.sh"
