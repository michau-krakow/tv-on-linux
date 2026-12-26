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

One scan file with every European TV channel as DVB-T2, PLP 0:

```bash
# DVB-T2 scan file: VHF E2–E4, E5–E12 (7 MHz) and UHF 21–69 (8 MHz)
entry() { printf '[%s]\n\tDELIVERY_SYSTEM = DVBT2\n\tFREQUENCY = %s\n\tBANDWIDTH_HZ = %s\n\tSTREAM_ID = 0\n\n' "$1" "$2" "$3"; }
{
  for ch in 2 3 4;        do entry "E$ch"  $(( (365 + 70*ch) * 100000 )) 7000000; done
  for ch in $(seq 5 12);  do entry "E$ch"  $(( (1425 + 70*ch) * 100000 )) 7000000; done
  for ch in $(seq 21 69); do entry "CH$ch" $(( (306 + 8*ch) * 1000000 ))  8000000; done
} > dvb-t2.conf

grep -c '^\[' dvb-t2.conf     # 60

dvbv5-scan -a 0 -f 1 -T 2 -o channels.conf dvb-t2.conf
```

The full band takes about **25 minutes** on a Pi 4. `-T 2` doubles the timeouts, which helps T2 lock on marginal signals, and is most of the reason it is slow. To save time, scan UHF 21–48 only (where Polish TV lives today):

```bash
for ch in $(seq 21 48); do printf '[CH%s]\n\tDELIVERY_SYSTEM = DVBT2\n\tFREQUENCY = %s\n\tBANDWIDTH_HZ = 8000000\n\tSTREAM_ID = 0\n\n' $ch $(( (306+8*ch)*1000000 )); done > uhf-t2.conf
```

The same steps are in [`scripts/`](../scripts/): [`make-fullband.sh`](../scripts/make-fullband.sh) writes `dvb-t2.conf` and [`scan-dvb-t2.sh`](../scripts/scan-dvb-t2.sh) scans it into `channels.conf`.

**A mux still on old DVB-T** (MUX-8 in some regions) needs a second pass from a separate file, because `dvbv5-scan` skips a frequency it has already seen in the same file:

```bash
sed 's/DVBT2/DVBT/; /STREAM_ID/d' dvb-t2.conf > dvb-t.conf
dvbv5-scan -a 0 -f 1 -T 2 -o channels-t.conf dvb-t.conf
cat channels-t.conf >> channels.conf 2>/dev/null     # only written if it found anything
```

## Step 3: find your stations

```bash
# How many services
grep -c '^\[' channels.conf

# Which frequency carries which service
awk '/^\[/{n=$0} /FREQUENCY/{print $3/1e6" MHz "n}' channels.conf | sort -n

# Just the muxes and a service count per mux
awk '/FREQUENCY/{print $3/1e6}' channels.conf | sort -n | uniq -c
```

Compare the frequencies with the gov.pl finder to see which transmitter you are receiving. If a mux is missing, the signal from that direction may be weaker, or it may come from a different mast.

### Example result (house antenna, Pi 4, December 2026)

Full-band DVB-T2 scan, 60 frequencies: **67 services on 5 muxes**, C/N 22–28 dB, all `Lock (0x1f)`. Nothing on VHF.

| Frequency | UHF ch | Mux | TV | Radio | Examples |
|-----------|:------:|-----|:--:|:-----:|----------|
| 474 MHz | 21 | MUX-1 *(TV + radio)* | 12 | 18 | Polsat News, TVN 24, TVN Turbo, Eurosport 1/2, Eleven Sports 1/2; RMF FM, Radio ZET, TOK FM |
| 482 MHz | 22 | MUX-3 (TVP) | 13 | – | TVP1, TVP2, TVP3 (regional), TVP Info, TVP Sport, TVP Kultura |
| 490 MHz | 23 | MUX-2 (commercial) | 8 | – | Polsat, **TVN**, TV4, TV Puls, TVN 7, Puls 2, TV6, Super Polsat |
| 506 MHz | 25 | MUX-6 (TVP) | 8 | – | TVP Polonia, TVP Dokument, TVP Rozrywka, TVP Nauka, Belsat |
| 650 MHz | 43 | local / MUX-4 | 8 | – | Eska TV, TTV, Polo TV, Antena HD, TV Trwam, Stopklatka, Fokus TV, Wydarzenia 24 |
| 594 MHz | 36 | ? | – | – | Locks (C/N 24.9 dB) but the scan saves no services. Not investigated yet |

The mux names in the table are a best guess from the channel line-ups; check them in the gov.pl finder for your transmitter. The scan reports frequencies with a small offset (e.g. `490024862`), which is the tuner's measured centre and is fine to keep.

## Step 4: verify a channel

```bash
dvbv5-zap -a 0 -f 1 -c channels.conf "TVN" -p -t 20 -o test.ts
ffprobe -hide_banner test.ts 2>&1 | grep -E 'Stream|Program'
ffplay test.ts
```

Expect `hevc` 1920x1080 video. If it plays smoothly, the whole chain works.

Real result for TVN (490 MHz, December 2026): HEVC 1920x1080 at 50 fps, E-AC3 audio (Polish) plus AC3 (original language), DVB teletext and DVB subtitles. 20 s of the one service is about 11 MB. A few `Could not find ref with POC` / `PPS id out of range` messages at the very start are normal: the recording begins in the middle of a group of pictures, and decoding settles at the first keyframe.

Watch it live (Pi 4, hardware HEVC):

```bash
dvbv5-zap -a 0 -f 1 -c channels.conf TVN -p -o - | mpv --hwdec=drm --vo=dmabuf-wayland -
```

## Step 5: make it permanent

`channels.conf` is fine for desktop players. For a TV setup, give the same frequencies to TVHeadend as muxes on frontend1 ([page 6](06-tvheadend.md)). TVHeadend then rescans and follows changes when broadcasters move services.

## Troubleshooting

| Symptom | Likely cause | Fix |
|---------|--------------|-----|
| No `channels.conf` written | Nothing locked | Step 1 first |
| Only half of the frequencies scanned | T and T2 entries with the same frequency in one file | Two separate files |
| All `(0x00)`, flat "signal" value | No usable RF, or the wrong frontend | Check `dvb-fe-tool -a 0 -f 1`, use the house antenna |
| `Sync (0x0f)`, never lock | Signal too weak/noisy for 256-QAM | Better antenna or placement, try another mux |
| Channels that locked before now stop at `Sync (0x0f)`, on every mux | Tuner stuck after long use (seen after two days and many tune cycles) | Reload the driver (below) or replug the stick |
| One mux stops at `Sync`, the others lock | Reception on that frequency (transmitter work, interference, antenna moved) | Rescan that frequency later; nothing to fix in software |
| `dvbv5-zap ... -o - \| mpv -` opens no window | No lock, so no data: mpv waits forever at `Reading from stdin...` | Check the lock with `-m` first |
| `/dev/dvb` missing | `rtl-sdr` blacklist file in `/etc/modprobe.d/`, or SDR mode active | Remove the blacklist, `sudo modprobe dvb_usb_rtl28xxu` |
| Picture glitches or loops through TVHeadend | TVHeadend polling the tuner every second loses packets | Turn on *Force old status* ([page 6](06-tvheadend.md#stop-the-tuners-statistics-polling)) |
| Picture glitches every few seconds, without TVHeadend | Kernel bug 217808 on this stick | Known, unresolved upstream |
| Active antenna stops working | The stick gives no 5 V antenna power | Use a powered splitter or the amplifier's own PSU |

### No picture: check the lock first

When a player shows nothing, look at the tuner before the player. mpv opens its window only after it gets data, which can take about 10 s even when everything works.

```bash
dvbv5-zap -a 0 -f 1 -c channels.conf "TTV" -m      # want Lock (0x1f); Ctrl+C to stop
```

If every mux shows only `Sync (0x0f)` although they locked before, stop everything that uses the tuner (TVHeadend included: `sudo systemctl stop tvheadend`) and reload the driver:

```bash
sudo modprobe -r dvb_usb_rtl28xxu && sudo modprobe dvb_usb_rtl28xxu
```

Then test each mux, using one service from each:

```bash
for f in $(awk '/FREQUENCY/{print int($3/1e6)}' channels.conf | sort -un); do
  ch=$(awk -v f=$f '/^\[/{n=substr($0,2,length($0)-2)} /FREQUENCY/{if(int($3/1e6)==f){print n; exit}}' channels.conf)
  timeout -s INT 12 dvbv5-zap -a 0 -f 1 -c channels.conf "$ch" -m 2>&1 | tr '\r' '\n' | grep -E 'Lock|Sync' | tail -n 1 | sed "s/^/$f MHz: /"
done
```

Seen in December 2026: after two days of testing, all muxes stopped at `Sync`. A driver reload brought back four of the five; 490 MHz (TVN, Polsat) still stopped at `Sync` even with a fresh scan, so that one was reception.

## Alternative: blind scan

`w_scan2` scans without a frequency list and can write VLC playlists:

```bash
w_scan2 -ft -c PL -L > channels.xspf      # VLC playlist
w_scan2 -ft -c PL -X > channels.zap       # zap format
```

It is slower than a targeted `dvbv5-scan`, and `dvbv5-scan` handles T2 well, so use `w_scan2` as a fallback.
