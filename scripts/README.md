# Helper scripts

Small scripts used while testing the KOM1060 / Astrometa stick. Each docs page also shows the plain bash commands, so you don't need them.

All scripts use adapter 0, frontend 1 (the Sony CXD2837ER, the one that does DVB-T2) and work in the **current folder**. Keep scan files and recordings in a working folder outside the repo, for example `~/dvb`.

| Script | What it does | Time |
|--------|--------------|------|
| [`kom1060-test.sh`](kom1060-test.sh) | Quick check: USB ID, kernel drivers, blacklist, `/dev/dvb` nodes, `video` group, frontends. No scan | ~2 s |
| [`make-fullband.sh`](make-fullband.sh) | Writes `dvb-t2.conf`: VHF E2–E12 (7 MHz) + UHF 21–69 (8 MHz), 60 frequencies, DVB-T2 PLP 0 | instant |
| [`scan-dvb-t2.sh`](scan-dvb-t2.sh) | Scans `dvb-t2.conf` and writes `channels.conf` | ~25 min |
| [`play.sh`](play.sh) | Records 30 s of one channel from `channels.conf`, prints the codecs, plays the clip with ffplay | ~35 s |
| [`conf2vlc.sh`](conf2vlc.sh) | Converts `channels.conf` into a VLC playlist (one self-tuning entry per service) | instant |
| [`tvh-mux-errors.py`](tvh-mux-errors.py) | Streams one channel per mux through TVHeadend and counts tuner errors (te, cc, unc) per 60 s. Run with nothing else watching | ~6 min |
| [`fe-stats-poll.py`](fe-stats-poll.py) | Reads the tuner's statistics (full, or lock status only) at a set interval and logs each read. For testing whether reads lose packets | as long as you run it |
| [`ts-gap-watch.py`](ts-gap-watch.py) | Reads a TS from stdin (pipe `dvbv5-zap … -o -` into it) and logs every packet gap and damaged packet with its time | as long as you run it |
| [`rpi-hevc-dec-fix.sh`](rpi-hevc-dec-fix.sh) | Builds the Pi's HEVC decoder driver with [`rpi-hevc-dec-keep-failed-refs.patch`](rpi-hevc-dec-keep-failed-refs.patch), so one damaged frame doesn't break decoding until the next IDR. `build`, `load` (until reboot), `install`, `uninstall` | ~1 min |
| [`upstream/`](upstream/) | The same fix as a `git format-patch` against `rpi-6.18.y`, for the pull request ([summary](../docs/rpi-hevc-dec-patch.md)) | – |
| [`kodi-cec-watcher.py`](kodi-cec-watcher.py) | Service: Kodi follows the TV over HDMI-CEC. TV on and on the Pi's input plays the last channel, TV off stops. See [Kodi CEC watcher](#kodi-cec-watcher) | runs always |
| [`kodi-fullscreen-toggle.xml`](kodi-fullscreen-toggle.xml) | Kodi keymap: the blue remote key and the middle mouse button toggle fullscreen and window. Copy to `~/.kodi/userdata/keymaps/` and restart Kodi | – |

Requirements: `dvb-tools` (or `v4l-utils`), `ffmpeg`, `mpv`.

## Test procedure

### 1. Check the stick

```bash
~/tv-on-linux/scripts/kom1060-test.sh
```

Pass: the USB line shows `15f4:0131`, the four modules `dvb_usb_rtl28xxu rtl2832 cxd2841er r820t` are loaded, `/dev/dvb/adapter0/` has `frontend0` and `frontend1`, and frontend1 lists `DVBT2`. Anything marked `!!` needs fixing first ([page 2](../docs/02-rebel-kom1060.md)).

### 2. Check the antenna on one known mux (optional, 10 s)

```bash
mkdir -p ~/dvb && cd ~/dvb
printf '[T]\n\tDELIVERY_SYSTEM = DVBT2\n\tFREQUENCY = 490000000\n\tBANDWIDTH_HZ = 8000000\n\tSTREAM_ID = 0\n' > one.conf
dvbv5-zap -a 0 -f 1 -c one.conf -m T          # Ctrl+C after a few lines
```

Pass: `Lock (0x1f)` with C/N of 20 dB or more. `Sync (0x0f)` or `(0x00)` means fix the antenna before scanning, or the scan will find nothing.

### 3. Full-band scan

```bash
cd ~/dvb
~/tv-on-linux/scripts/make-fullband.sh        # 60 frequencies in dvb-t2.conf
~/tv-on-linux/scripts/scan-dvb-t2.sh          # about 25 minutes, writes channels.conf
```

Pass: `channels.conf` exists. Summarise it:

```bash
grep -c '^\[' channels.conf                                # services
awk '/FREQUENCY/{print int($3/1e6)" MHz"}' channels.conf | sort -n | uniq -c   # services per mux
```

Reference result (house antenna, December 2026): 67 services on 474, 482, 490, 506 and 650 MHz.

### 4. Playback

```bash
cd ~/dvb
dvbv5-zap -a 0 -f 1 -c channels.conf TVN -p -t 20 -o tvn.ts      # record 20 s
ffprobe -hide_banner -v error -show_entries stream=codec_type,codec_name,width,height,r_frame_rate -of compact tvn.ts
dvbv5-zap -a 0 -f 1 -c channels.conf TVN -p -o - | mpv --hwdec=drm --vo=dmabuf-wayland -   # live, q to quit
```

Pass: `hevc` 1920x1080 at 50/1, `eac3` audio, and mpv prints `Using hardware decoding (drm)` and `VO: [dmabuf-wayland]`. A few HEVC reference errors in the first second are normal.

`./play.sh "TVN"` does the record + ffprobe + ffplay part in one go (ffplay decodes in software, so it is a codec check, not a smoothness test).

## Notes

- `dvbv5-scan` skips a frequency it has already seen in the same file, so a DVB-T pass (for a mux still on old DVB-T) needs its own file. See [page 4](../docs/04-frequency-scanning.md#step-2-full-band-scan-in-plain-bash).
- **No window, no picture:** check the lock first (`dvbv5-zap ... -m`, step 2). mpv opens its window only when data arrives (about 10 s). Muxes that used to lock show only `Sync (0x0f)`: [page 4](../docs/04-frequency-scanning.md#no-picture-check-the-lock-first).
- Only one program can use the tuner at a time. Stop `dvbv5-zap`, VLC or TVHeadend before running a scan.

## Kodi CEC watcher

[`kodi-cec-watcher.py`](kodi-cec-watcher.py) with [`kodi-cec-watcher@.service`](kodi-cec-watcher@.service) makes Kodi behave like a TV tuner. It needs `cec-ctl` (`v4l-utils`), Kodi with JSON-RPC on TCP 9090, and Kodi's CEC settings from the [user manual](../docs/kodi-tv-user-manual.md#turn-the-tv-off-and-on).

- **How it knows the TV's state:** it asks the TV for its power state every 4 s, and it listens to all CEC traffic (`cec-ctl --monitor`) for the input the TV shows (`ACTIVE_SOURCE`, `SET_STREAM_PATH`, `ROUTING_CHANGE`).
- **What it does:** TV on and showing our physical address (4.0.0.0 here) plays the last channel, starting Kodi first if needed. TV off or another input stops playback. Only changes trigger it, so Jellyfin or menus are left alone while the TV stays on.
- **What it never does:** send power-on or input-switch commands. A reboot leaves the TV off.
- **Permissions:** it runs as your user. Monitor mode needs `CAP_NET_ADMIN`, which the unit grants; `/dev/cec0` needs the `video` group.
- **Last channel:** `~/.local/state/kodi-cec-watcher/last-channel.json`. Before the first one, `--default-channel` (TVN).

```bash
sudo install -m 755 scripts/kodi-cec-watcher.py /usr/local/bin/kodi-cec-watcher
sudo install -m 644 scripts/kodi-cec-watcher@.service /etc/systemd/system/
sudo systemctl daemon-reload
sudo systemctl enable --now kodi-cec-watcher@$USER
journalctl -u kodi-cec-watcher@$USER -f      # add -v to ExecStart for every CEC message
```

Kodi itself starts at login from `~/.config/autostart/kodi.desktop` (`Exec=kodi --audio-backend=pulseaudio`).

