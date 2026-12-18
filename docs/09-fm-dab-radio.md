# 9. FM and DAB+ radio with the same stick

[← Back to README](../README.md)

The RTL2832P + R828D inside Astrometa-type sticks (Rebel KOM1060) is a standard **RTL-SDR**, and `15f4:0131` is in librtlsdr's device list. It can receive FM (87.5–108 MHz) and DAB+ (Band III, 174–240 MHz).

**TV and radio cannot run at the same time.** SDR mode needs the DVB driver unloaded.

## Switch to SDR mode

```bash
sudo apt install rtl-sdr welle.io jq curl
sudo rmmod dvb_usb_rtl28xxu
rtl_test -t            # should report "Found Rafael Micro R828D tuner"
```

Back to TV:

```bash
sudo modprobe dvb_usb_rtl28xxu
```

Installing `rtl-sdr` may add a blacklist file in `/etc/modprobe.d/` that stops `dvb_usb_rtl28xxu` loading at boot. Remove or comment it out if you want TV to come up automatically.

## Antenna

A UHF TV antenna is weak at FM and Band III. An FM/VHF antenna, or a 75 cm wire on the centre pin for a quick test, works better.

## FM

Scan the band and list the strongest frequencies:

```bash
rtl_power -f 87.5M:108M:100k -g 40 -i 10 -1 fm.csv
awk -F', ' '{for(i=7;i<=NF;i++) printf "%.1f %s\n",($3+(i-7)*$5)/1e6,$i}' fm.csv \
  | sort -k2 -nr | awk '!s[$1]++' | head -30 | sort -n
```

Listen:

```bash
rtl_fm -M wbfm -f 99.1M -s 200k -r 48k -g 40 - | aplay -r 48000 -f S16_LE
```

## DAB+

Polish DAB+ multiplexes (Polskie Radio national/regional, commercial and local muxes) use different blocks in each region, so try all Band III blocks:

```bash
for ch in 5A 5B 5C 5D 6A 6B 6C 6D 7A 7B 7C 7D 8A 8B 8C 8D 9A 9B 9C 9D 10A 10B 10C 10D \
          11A 11B 11C 11D 12A 12B 12C 12D 13A 13B 13C 13D 13E 13F; do
  welle-cli -c $ch -w 7979 >/dev/null 2>&1 & p=$!
  sleep 12
  echo "$ch: $(curl -s localhost:7979/mux.json | jq -c '[.ensemble.label.label, (.services|length)]' 2>/dev/null)"
  kill $p; wait $p 2>/dev/null
done
```

The `jq` path is untested. If every line is empty, run `curl -s localhost:7979/mux.json | jq .` once on a block that has a mux and adjust the field names.

Listen:

```bash
welle-cli -c 12A -w 7979          # then open http://<host>:7979 in a browser
welle-cli -c 12A -p "Jedynka"     # play one station through ALSA
```

## Sources

- LinuxTV wiki, Astrometa DVB-T2: <https://linuxtv.org/wiki/index.php/Astrometa_DVB-T2>
- LibreELEC test of an RTL2832P DVB-T2/DAB/SDR stick: <https://forum.libreelec.tv/thread/26515-tested-dvb-multimedia-usb-adapter-with-dvb-t2-dvb-c-dab-sdr-rtl2832p/>
- WorldDAB, Poland: <https://worlddab.org/countries/poland/multiplexes>
