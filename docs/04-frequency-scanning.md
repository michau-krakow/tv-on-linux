# 4. Frequency scanning manual: building VHF/UHF scan files and finding stations

[← Back to README](../README.md)

This page builds scan files in plain bash, gets a first lock, scans the whole band, and turns the result into a list of local multiplexes (muxes). It uses `dvbv5-scan` from [page 3](03-dvb-tools.md).

## European channel plan

| Band | Channels | Bandwidth | Centre frequency | Range |
|------|----------|-----------|------------------|-------|
| VHF band I | E2–E4 | 7 MHz | `f = 36.5 + 7·ch` MHz | 50.5–64.5 MHz |
| VHF band III | E5–E12 | 7 MHz | `f = 142.5 + 7·ch` MHz | 177.5–226.5 MHz |
| UHF band IV/V | 21–69 | 8 MHz | `f = 306 + 8·ch` MHz | 474–858 MHz |

There is no channel E1. Band I is hardly used for TV any more, and on Astrometa sticks only frontend1 can tune it (frontend0 starts at 174 MHz).

In Poland (and much of the EU), **channels 49–69 (694–862 MHz) were cleared for mobile networks**. Scanning them is harmless but normally finds nothing. Current TV lives in **UHF 21–48** and **VHF band III**.

### Polish multiplexes (2026)

| Mux | System | Band | Notes |
|-----|--------|------|-------|
| MUX-1 | DVB-T2 HEVC | UHF | |
| MUX-2 | DVB-T2 HEVC | UHF | |
| MUX-3 (TVP) | DVB-T2 HEVC | UHF | Regional TVP3. Example in this repo: 482 MHz (ch 22) |
| MUX-6 | DVB-T2 HEVC | UHF | |
| MUX-8 | DVB-T (MPEG-4) → DVB-T2 | **VHF band III** | Switch to T2 was planned for early 2026. Scan both T and T2 |

Frequencies are regional. Look up your nearest transmitter in the government finder: <https://www.gov.pl/web/dvbt2/wyszukiwarka-ntc>. You can also read them from your TV's signal information screen.

## Step 1: get one lock first

Until one frequency locks, no scan will find anything. Use a frequency you know.

```bash
printf '[T]\n\tDELIVERY_SYSTEM = DVBT2\n\tFREQUENCY = 482000000\n\tBANDWIDTH_HZ = 8000000\n\tSTREAM_ID = 0\n' > one.conf
dvbv5-zap -a 0 -f 1 -c one.conf -m T          # Ctrl+C to stop
```

Move the antenna while you watch the status:

- `(0x00)` → nothing. Check the antenna, cable and frontend number.
- `Sync (0x0f)` → signal present but too weak or noisy. Improve the antenna and keep the stick away from the computer.
- `Lock (0x1f)` → good. Now run the scan:

```bash
dvbv5-scan -a 0 -f 1 -T 2 -v -o mux-channels.conf one.conf
```

## Step 2: full-band scan in plain bash

Build two files, one for each delivery system, because `dvbv5-scan` drops repeated frequencies within a file.

```bash
# DVB-T2 scan file: VHF E2–E4, E5–E12 (7 MHz) and UHF 21–69 (8 MHz)
entry() { printf '[%s]\n\tDELIVERY_SYSTEM = DVBT2\n\tFREQUENCY = %s\n\tBANDWIDTH_HZ = %s\n\tSTREAM_ID = 0\n\n' "$1" "$2" "$3"; }
{
  for ch in 2 3 4;        do entry "E$ch"  $(( (365 + 70*ch) * 100000 )) 7000000; done
  for ch in $(seq 5 12);  do entry "E$ch"  $(( (1425 + 70*ch) * 100000 )) 7000000; done
  for ch in $(seq 21 69); do entry "CH$ch" $(( (306 + 8*ch) * 1000000 ))  8000000; done
} > full-t2.conf

# Same list as DVB-T (no STREAM_ID)
sed 's/DVBT2/DVBT/; /STREAM_ID/d' full-t2.conf > full-t.conf

grep -c '^\[' full-t2.conf     # 60
```

Faster, UHF 21–48 only:

```bash
for ch in $(seq 21 48); do printf '[CH%s]\n\tDELIVERY_SYSTEM = DVBT2\n\tFREQUENCY = %s\n\tBANDWIDTH_HZ = 8000000\n\tSTREAM_ID = 0\n\n' $ch $(( (306+8*ch)*1000000 )); done > uhf-t2.conf
sed 's/DVBT2/DVBT/; /STREAM_ID/d' uhf-t2.conf > uhf-t.conf
```

Scan both passes and merge:

```bash
dvbv5-scan -a 0 -f 1 -T 2 -o ch-t2.conf full-t2.conf
dvbv5-scan -a 0 -f 1 -T 2 -o ch-t.conf  full-t.conf
cat ch-t2.conf ch-t.conf 2>/dev/null > channels.conf
```

Each pass takes a few minutes. `-T 2` doubles the timeouts, which helps T2 lock on marginal signals.

The same file builder is in [`scripts/mk-fullband.sh`](../scripts/mk-fullband.sh), and [`scripts/scan-pl.sh`](../scripts/scan-pl.sh) runs both passes for a list of MHz values.

## Step 3: find your stations

```bash
# How many services
grep -c '^\[' channels.conf

# Which frequency carries which service
awk '/^\[/{n=$0} /FREQUENCY/{print $3/1e6" MHz "n}' channels.conf | sort -n

# Just the muxes and a service count per mux
awk '/FREQUENCY/{print $3/1e6}' channels.conf | sort -n | uniq -c
```

A typical Polish result is 4–5 frequencies and about 30 services. Compare the frequencies with the gov.pl finder to see which transmitter you are receiving. If a mux is missing, the signal from that direction may be weaker, or it may come from a different mast.

## Step 4: verify a channel

```bash
dvbv5-zap -a 0 -f 1 -c channels.conf "TVP1 HD" -p -t 20 -o test.ts
ffprobe -hide_banner test.ts 2>&1 | grep -E 'Stream|Program'
ffplay test.ts
```

Expect `hevc` 1920x1080 video. If it plays smoothly, the whole chain works.

## Step 5: make it permanent

`channels.conf` is fine for desktop players. For a TV setup, give the same frequencies to TVHeadend as muxes on frontend1 ([page 6](06-tvheadend.md)). TVHeadend then rescans and follows changes when broadcasters move services.

## Troubleshooting

| Symptom | Likely cause | Fix |
|---------|--------------|-----|
| No `channels.conf` written | Nothing locked | Step 1 first |
| Only half of the frequencies scanned | T and T2 entries with the same frequency in one file | Two separate files |
| All `(0x00)`, flat "signal" value | No usable RF, or the wrong frontend | Check `dvb-fe-tool -a 0 -f 1`, use the house antenna |
| `Sync (0x0f)`, never lock | Signal too weak/noisy for 256-QAM | Better antenna, USB extension, try another mux |
| `/dev/dvb` missing | `rtl-sdr` blacklist file in `/etc/modprobe.d/`, or SDR mode active | Remove the blacklist, `sudo modprobe dvb_usb_rtl28xxu` |
| Picture glitches every few seconds | Kernel bug 217808 on this stick | Known, unresolved upstream |
| Active antenna stops working | The stick gives no 5 V antenna power | Use a powered splitter or the amplifier's own PSU |

## Alternative: blind scan

`w_scan2` scans without a frequency list and can write VLC playlists:

```bash
w_scan2 -ft -c PL -L > channels.xspf      # VLC playlist
w_scan2 -ft -c PL -X > channels.zap       # zap format
```

It is slower than a targeted `dvbv5-scan`, and `dvbv5-scan` handles T2 well, so use `w_scan2` as a fallback.
