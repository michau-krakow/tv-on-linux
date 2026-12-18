#!/usr/bin/env bash
# Build dvbv5-scan files for the full band: VHF E2-E12 (7 MHz) + UHF 21-69 (8 MHz, up to 858 MHz).
# Writes full-t2.conf and full-t.conf (separate, because dvbv5-scan skips repeated frequencies).

entry() {
  printf '[%s]\n\tDELIVERY_SYSTEM = DVBT2\n\tFREQUENCY = %s\n\tBANDWIDTH_HZ = %s\n\tSTREAM_ID = 0\n\n' "$1" "$2" "$3";
}


{
  for ch in 2 3 4;           do entry "E$ch"  $(( (365 + 70*ch) * 100000 )) 7000000; done  # 50.5-64.5 MHz
  for ch in $(seq 5 12);     do entry "E$ch"  $(( (1425 + 70*ch) * 100000 )) 7000000; done # 177.5-226.5 MHz
  for ch in $(seq 21 69);    do entry "CH$ch" $(( (306 + 8*ch) * 1000000 ))  8000000; done # 474-858 MHz
} > full-t2.conf

sed 's/DVBT2/DVBT/; /STREAM_ID/d' full-t2.conf > full-t.conf

echo "$(grep -c '^\[' full-t2.conf) frequencies in full-t2.conf and full-t.conf"
