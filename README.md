# TV on Linux: DVB-T2 with a USB tuner, Raspberry Pi, TVHeadend and Kodi

A practical reference for watching free-to-air terrestrial TV (DVB-T / DVB-T2 HEVC) on Linux with a cheap USB tuner.
It covers choosing the tuner, getting the driver working, scanning channels by hand, watching in a desktop player, and building a full media center with TVHeadend and Kodi on a Raspberry Pi. 
It also covers what to expect on Android.

The examples come from a real setup in Poland (DVB-T2 HEVC, 256-QAM) with a Rebel KOM1060 stick (Astrometa clone, USB `15f4:0131`, RTL2832P + R828D + Sony CXD2837ER) on a Raspberry Pi 4 and Pi 5.
Most of it applies to any DVB-T2 country and any Linux-supported stick.

## The chain in one picture

```
antenna ─► USB tuner ─► kernel driver ─► /dev/dvb/adapter0 ─► backend (TVHeadend) ─► clients (Kodi, VLC, Jellyfin, phone)
                         rtl28xxu          frontend1 = T2       scans, EPG, DVR,          decode HEVC and show it
                         cxd2841er         dvr0 = stream        HTSP :9982 / HTTP :9981
                         r820t
```

Without a backend, a desktop app (VLC, mpv, Kaffeine) opens `/dev/dvb` itself, and nothing else can use the tuner at the same time.

## Contents

| # | Page | What you get |
|---|------|--------------|
| 1 | [Choosing a tuner](docs/01-tuner-comparison.md) | Chip architectures, what makes a stick DVB-T2 capable, comparison tables, what to check before buying |
| 2 | [Rebel KOM1060 in detail](docs/02-rebel-kom1060.md) | Chips, USB ID, kernel modules, the two frontends, dmesg, known issues |
| 3 | [Intro to dvb-tools](docs/03-dvb-tools.md) | Installing `dvbv5-scan`, `dvbv5-zap`, `dvb-fe-tool`, `dvb-format-convert`; what each does and how to read their output |
| 4 | [Frequency scanning manual](docs/04-frequency-scanning.md) | Building VHF/UHF scan files by hand, getting a first lock, full-band scan, finding your local muxes |
| 5 | [Apps for watching TV](docs/05-watching-apps.md) | VLC, mpv, ffplay, Kaffeine in a window and fullscreen; media centers (Kodi, MythTV, VDR, Jellyfin) compared |
| 6 | [TVHeadend review and setup](docs/06-tvheadend.md) | What it does, native vs Docker vs LibreELEC add-on, first-time configuration, streaming to the LAN |
| 7 | [Kodi deployment guide](docs/07-kodi-deployment.md) | What to install where, DVB-T via TVHeadend, CEC remote, add-ons (Jellyfin, YouTube, Netflix, Amazon), network shares |
| 8 | [Android considerations](docs/08-android.md) | Direct USB tuner on a phone (AndroidDvbDriver), Android as a network client, hubs, power, HEVC |
| 9 | [FM and DAB+ radio](docs/09-fm-dab-radio.md) | Using the same stick as an RTL-SDR for FM and DAB+ |

[`scripts/`](scripts/) holds helper scripts: a quick stick check, the full-band scan file builder, the scan, playback, a TVHeadend error counter, the Kodi CEC watcher service and a Kodi keymap. See [scripts/README.md](scripts/README.md) for the test procedure. The docs pages also give the plain bash commands, so the test scripts are optional.

The one-page [Kodi TV user manual](docs/kodi-tv-user-manual.md) covers daily use of the Pi 4 setup. [rpi-hevc-dec-patch.md](docs/rpi-hevc-dec-patch.md) is the bug report and patch for the Pi's HEVC decoder driver, ready to send upstream.

## Quick start

```bash
# 1. Tools (Debian, Ubuntu, Raspberry Pi OS)
sudo apt install dvb-tools ffmpeg

# 2. Is the stick there?
lsusb | grep -i -e 15f4 -e rtl
ls /dev/dvb/adapter0/                       # demux0  dvr0  frontend0  frontend1  net0
dvb-fe-tool -a 0 -f 1                       # Device Sony CXD2837ER DVB-T/T2/C demodulator [...]

# 3. One known frequency first (example: 482 MHz, UHF ch 22)
printf '[T]\n\tDELIVERY_SYSTEM = DVBT2\n\tFREQUENCY = 482000000\n\tBANDWIDTH_HZ = 8000000\n\tSTREAM_ID = 0\n' > mux3.conf
dvbv5-zap -a 0 -f 1 -c mux3.conf -m T        # wait for "Lock (0x1f)", Ctrl+C
dvbv5-scan -a 0 -f 1 -T 2 -o mux3-stations.conf mux3.conf

# 4. Watch
dvbv5-zap -a 0 -f 1 -c mux3-stations.conf -r "TVP1" &   # use a name from mux3-stations
mpv --hwdec=drm --vo=dmabuf-wayland /dev/dvb/adapter0/dvr0   # Pi hardware HEVC, see page 5
```

Then read [page 4](docs/04-frequency-scanning.md) for the full-band scan and [page 6](docs/06-tvheadend.md) to make it permanent.

## Recommended setup (short version)

- **Tuner:** a stick with a real DVB-T2 demodulator that your kernel supports (see page 1). Use a proper roof or outdoor antenna on coax. A small indoor whip is often not enough for 256-QAM DVB-T2.
- **Backend:** TVHeadend on the Pi (LibreELEC add-on) or on a server (Docker, host networking).
- **Front-end:** Kodi with the Tvheadend HTSP client (`pvr.hts`) on a Pi 4 or Pi 5 over HDMI. The TV remote works through HDMI-CEC.
- **Everything else:** any Kodi, VLC, Jellyfin or phone on the LAN watches through TVHeadend.

## Lessons learned

1. **Check the demodulator, not the tuner chip.** RTL2832U + R820T/R828D alone is DVB-T only. DVB-T2 needs a second demod chip (CXD2837ER, CXD2841ER, MN88472/3, Si2168).
2. **Pick the right frontend.** Astrometa-type sticks show two frontends. `frontend0` (RTL2832) is DVB-T only; `frontend1` (Sony) does T/T2/C.
3. **Ignore the "Signal dBm" number** that `cxd2841er` reports. It even jumps to 150 dBm with the antenna unplugged. Read the status bits instead: `0x1f` is LOCK, `0x0f` is sync without lock.
4. **No lock means no channels file.** `dvbv5-scan` writes nothing when no service is found, which looks like a bug but isn't.
5. **`dvbv5-scan` skips repeated frequencies in one file.** Scan DVB-T2 and DVB-T in two separate passes.
6. **Antenna and placement matter most.** Indoor 0.5 m antenna: sync only, no lock. Same stick on a proper antenna cable: instant lock.
7. **Decoding is the host's job.** Pi 5 decodes HEVC in hardware but H.264 only in software. Pi 4 has hardware decoders for both.
8. **mpv on a Pi desktop needs `--hwdec=drm --vo=dmabuf-wayland`.** `--hwdec=drm` alone gives a **blue window** (`mapping DRM dmabuf failed`), because mpv's default Vulkan output cannot import the Pi decoder's frames. Software decoding works but drops a quarter of the frames. With `dmabuf-wayland`: 0 drops at ~0.13 core.
9. **The full-band scan is slow.** 60 frequencies with `-T 2` take about 25 minutes. Scan once, then give TVHeadend only the muxes you found.
10. **TVHeadend: OK scan but no channels?** Force a rescan. The first scan can finish without reading the PMTs, and TVHeadend won't map or stream a service until it has them.
11. **No picture anywhere? Check the lock first.** The stick can get stuck at `Sync` after long use; reloading `dvb_usb_rtl28xxu` fixes it ([page 4](docs/04-frequency-scanning.md#no-picture-check-the-lock-first)).
12. **Video loops through TVHeadend? Stop the tuner's statistics polling.** Reading the stick's statistics loses packets, and the Pi 4's hardware decoder then repeats old frames until the next IDR frame. TVHeadend clamps its status period to 8 s, so only *Force old status* stops the reads ([page 6](docs/06-tvheadend.md#stop-the-tuners-statistics-polling)). Channels without IDR frames (TVP2) also need the patched decoder driver ([page 6](docs/06-tvheadend.md#fix-the-decoder-driver-rpi-hevc-dec)). Before blaming the antenna, compare with `dvbv5-zap … | mpv`, TVHeadend stopped.
13. **Kodi on a Pi OS desktop:** start it with `--audio-backend=pulseaudio`, keep VNC viewers off while it plays (they fill the CMA pool), and set the desktop to 50 Hz yourself ([page 7](docs/07-kodi-deployment.md)).

## Status of this repo

Written in December 2026 from a work in progress setup. Open items:

- [x] Full-band scan results and local mux list (5 muxes, 67 services, [page 4](docs/04-frequency-scanning.md#example-result-house-antenna-pi-4-december-2026))
- [ ] MUX-8 (VHF): the DVB-T2 scan found nothing on VHF; a DVB-T pass has not been run yet
- [ ] 594 MHz locks but gives no services: find out what it is
- [x] Playing a single channel over HDMI on the Pi, end to end (TVN, mpv with hardware HEVC on a Pi 4)
- [x] TVHeadend native on the Pi 4: 5 muxes, 39 channels, HTTP stream decoded in hardware by mpv ([page 6](docs/06-tvheadend.md#tested-setup-pi-os-trixie-native-package-december-2026))
- [x] Kodi on the Pi 4 desktop with TVHeadend, CEC remote navigation, and Kodi following the TV's power and input ([page 7](docs/07-kodi-deployment.md), [user manual](docs/kodi-tv-user-manual.md))
- [x] Video loops through TVHeadend found and fixed ([page 6](docs/06-tvheadend.md#stop-the-tuners-statistics-polling))
- [x] TVP2 loops that never ended: the channel sends no IDR frames, and a bug in `rpi-hevc-dec` makes one failed frame break every later one until an IDR. Fixed with a 19-line driver patch ([page 6](docs/06-tvheadend.md#fix-the-decoder-driver-rpi-hevc-dec))
- [ ] Send the `rpi-hevc-dec` patch to Raspberry Pi: branch, summary and steps in [rpi-hevc-dec-patch.md](docs/rpi-hevc-dec-patch.md)
- [x] The remaining gap every 2 minutes through TVHeadend: its status period is clamped to 8 s; *Force old status* stopped the reads (0 gaps in 15 min)
- [ ] Watch TVP2 in Kodi with the patched driver (installed 26 December 2026) for a few days; `uninstall` it if anything goes wrong
- [ ] Android direct-USB test (OnePlus 12 + hub)

## License

Choose a license before publishing, for example CC BY 4.0 for the docs and MIT for the scripts.
