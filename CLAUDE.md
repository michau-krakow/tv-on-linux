# CLAUDE.md

A docs repo, written while setting up live DVB-T2 TV on a Raspberry Pi 4: a USB tuner, then TVHeadend, then Kodi on a Samsung TV. `README.md` has the page index. Pages 1–9 are in `docs/`, plus a one-page user manual (`docs/kodi-tv-user-manual.md`) and the upstream bug report for the decoder driver (`docs/rpi-hevc-dec-patch.md`; its branch is in `~/src/rpi-linux`). `scripts/README.md` lists the helper scripts and the test procedure.

## The machine (this Pi is the test bench)

- **Pi 4, 4 GB, Pi OS Trixie with the labwc Wayland desktop.** The Samsung TV is on HDMI-A-1 (TV input HDMI 4, CEC physical address 4.0.0.0), at 1920x1080 50 Hz. 50 Hz is set in `~/.config/kanshi/config`.
- **Tuner:** Rebel KOM1060 / Astrometa, USB `15f4:0131`. Always use **adapter 0, frontend 1** (the Sony CXD2837ER). It's one tuner: TVHeadend, `dvbv5-zap` and scans exclude each other.
- **Channel list:** `~/dvb/channels.conf`. Recordings and scan output go in `~/dvb`, never in the repo; `.gitignore` drops `*.conf`, `*.ts` and `*.log`.
- **TVHeadend:** native package, `tvheadend.service`, config in `/var/lib/tvheadend`. API on `http://127.0.0.1:9981/api`, with no password from 127.0.0.1. Muxes: 474, 482, 490, 506 and 650 MHz; TVN is on 490.
  - The Sony DVB-T frontend's UUID is `c48a97b87ba09ebb34d601a496b83bf9`. Its `status_period` is 8000 (TVHeadend clamps it to 250–8000) and `old_status` is on, so TVHeadend never reads the full statistics: each full read loses a TS packet about 1 time in 40 (page 6). Keep both.
- **HEVC decoder driver:** the stock `rpi-hevc-dec` never recovers from a damaged frame until an IDR (TVP2 sends none). `scripts/rpi-hevc-dec-fix.sh` builds it with the fix: `load` lasts until reboot, `install` keeps it (installed 26 December 2026; stock copy in `~/dvb/backup`). Check which one runs: `cat /sys/module/rpi_hevc_dec/srcversion` (stock is `F15C734B2F9386C6EAE6C8D` on 6.18.65); a patched one also taints the kernel.
- **Kodi 21:** autostarts at login from `~/.config/autostart/kodi.desktop`, with `--audio-backend=pulseaudio` (without it there's no sound). JSON-RPC is on TCP 9090 and the EventServer on UDP 9777. User keymaps are in `~/.kodi/userdata/keymaps/` and load only on a Kodi restart.
- **`kodi-cec-watcher@$USER.service`:** installed from `scripts/`, it makes Kodi follow the TV's power and input.
  - When it starts Kodi itself, Kodi runs as the transient user unit `kodi-tv`.
  - The installed unit has `-v` (debug) on ExecStart; the repo copy doesn't.
- **sudo** works without a password but prints `unable to resolve host raspi4`. That warning is harmless.
- **wayvnc** runs with `--gpu`. A connected viewer can take most of the 512 MB CMA pool, and then Kodi or mpv fails with `-12` or hangs on stop. Check `grep CmaFree /proc/meminfo`; `sudo systemctl restart wayvnc` frees it.

## Working with the user

- They often work over Claude Remote Control or VNC, and they watch the TV while you test. Before stopping Kodi, TVHeadend or a channel they're watching, say so.
- Run one hardware HEVC decode at a time. A second mpv or ffmpeg `-hwaccel drm` while Kodi plays shares the decoder and causes stutter by itself.
- Start GUI programs for the TV with `systemd-run --user --collect --unit=<name> …`, so they get the Wayland session and you can stop them by unit name.
- Commit only when asked, and push only when asked. The repo's author has no email, so commit with `git -c user.email= commit`. End messages with the Co-Authored-By line.

## Before you debug, check these first

| Symptom | First check | Where |
|---|---|---|
| No picture anywhere | Tuner lock: `dvbv5-zap -a 0 -f 1 -c ~/dvb/channels.conf TVN -m` (stop TVHeadend first) | page 4 |
| Every mux stuck at `Sync (0x0f)` | Reload `dvb_usb_rtl28xxu` | page 4 |
| Video loops or wobble, sound fine | TVHeadend `status_period`; then compare with `dvbv5-zap … \| mpv` | page 6 |
| Loop never ends until channel change (TVP2) | Is the patched `rpi-hevc-dec` loaded (srcversion)? The channel sends no IDR frames, and the stock driver recovers only at an IDR | page 6 |
| Gaps every 8 s through TVHeadend | `old_status` still on? Trace `cxd2841er_get_frontend` with ftrace | page 6 |
| Kodi hangs on stop, `-12` errors | CmaFree, wayvnc | page 7 |
| mpv blue window | Use `--hwdec=drm --vo=dmabuf-wayland` | page 5 |
| TV on, channel doesn't start | `journalctl -u kodi-cec-watcher@$USER -n 30` | manual |

Not useful as gauges:
- The `Signal` dBm from `cxd2841er`, and BER (always 0).
- Kernel `rpi-hevc-dec … Missing DPB AUX ent` messages: about 250 a minute even when the picture is clean.

## Writing the docs

- **Style:** plain English, short sentences, tables for comparisons, commands in fenced `bash` blocks.
- **Real results:** they go in dated "Tested …" sections with measured numbers, separate from general advice.
- **One home per fact:** keep each fact on the page it belongs to and link to it rather than copying it. For example, the stuck-tuner fix lives on page 4 and the status-period fix on page 6.
- **Anchors:** GitHub-style. When you rename a heading, update the links to it (`grep -rn '#old-anchor' .`).
- **Open items:** in the README's "Status of this repo" list.
