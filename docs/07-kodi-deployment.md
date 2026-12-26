# 7. Kodi deployment guide

[← Back to README](../README.md)

## What runs where

```
                    ┌────────────────────────── Raspberry Pi 5 (or Pi 4) ──────────────────────────┐
antenna ─► USB stick ─► kernel ─► TVHeadend (add-on or Docker) ─HTSP 127.0.0.1:9982─► Kodi ─HDMI+CEC─► TV
                    └───────────────────────────────────────────────────────────────────────────────┘
                                            │ HTSP / HTTP over LAN
                                            ▼
                      other Kodi, VLC, phone, Jellyfin (on Proxmox/NAS)
NAS ─SMB/NFS─► Kodi (films, series, music) and TVHeadend (recordings)
```

| Component | Where | Why |
|-----------|-------|-----|
| USB tuner | Pi, a USB 2 port or a short extension | An extension made no difference here; TVHeadend's statistics polling did ([page 6](06-tvheadend.md#stop-the-tuners-statistics-polling)) |
| TVHeadend | Same Pi (simplest) or a server | Owns the tuner, EPG, recordings |
| Kodi | Pi on the TV's HDMI | Front-end, decodes HEVC, CEC remote |
| Recordings / media | USB SSD or NAS | SD cards wear out |
| Jellyfin (optional) | Proxmox/NAS, not the Pi 5 | Transcoding needs a bigger CPU/GPU |

## Choose the base OS

| Base | Kodi | TVHeadend | Desktop | Choose when |
|------|------|-----------|:-------:|-------------|
| **LibreELEC 12.x** (Kodi 21). LE13 / Kodi 22 was at RC in Nov 2026 | Built in, boots straight into Kodi | Add-on from the LibreELEC repo | ❌ | **The Pi is a TV appliance (recommended)** |
| Raspberry Pi OS (Trixie) | `sudo apt install kodi kodi-pvr-hts` (Pi repo build) | Docker or apt | ✅ | The Pi also runs other things |
| OSMC | – | – | – | No Pi 5 build as of 2026 |

Use the Raspberry Pi repo's Kodi on Pi OS, not Flatpak, so HEVC hardware decoding works.

## Install: LibreELEC route

1. **Flash** LibreELEC with Raspberry Pi Imager (*Media player OS → LibreELEC → Pi 5*). Boot, go through the wizard, enable SSH and Samba if you want them.
2. **Hardware:** Pi 5 with 4 GB+, the official active cooler (software H.264 runs hot), official 27 W PSU, tuner on a USB extension, USB SSD for recordings.
3. **TVHeadend:** *Add-ons → Install from repository → LibreELEC Add-ons → Services → Tvheadend Server 4.3*. Configure it at `http://<pi>:9981` as on [page 6](06-tvheadend.md). Enable only frontend1.
4. **PVR client:** *Add-ons → Install from repository → Kodi Add-on repository → PVR clients → Tvheadend HTSP Client*. Configure: host `127.0.0.1`, HTSP port `9982`, user and password. Kodi reloads and *TV* appears in the main menu.
5. **Kodi settings for TV:**
   - *Settings → PVR & Live TV → General:* channel order, *Sync channel groups with backend* on.
   - *Settings → PVR & Live TV → Guide:* days to display.
   - *Settings → PVR & Live TV → Playback:* *Start playback minimised* off, *Switch channel immediately when using numeric keys* on.
6. **Picture:**
   - *Settings → Player → Videos → Adjust display refresh rate:* **On start/stop**. This works when Kodi owns the display (LibreELEC, GBM). Under a Wayland desktop it does nothing; see [Run the TV output at 50 Hz](#run-the-tv-output-at-50-hz).
   - *Settings → System → Display → Whitelist:* include **1080p50**, leave out 1080p25/30. With rate doubling, interlaced channels are deinterlaced to 50p with BWDIF at low CPU cost.
   - *Settings → Player → Videos → Allow hardware acceleration with DRM PRIME:* on (default on LibreELEC).
7. **CEC remote:** turn on CEC in the TV (Anynet+, SimpLink, Bravia Sync, EasyLink, Viera Link…). In Kodi: *Settings → System → Input → Peripherals → CEC Adapter*. The defaults power the TV on and switch its input when Kodi starts, so a reboot after a power cut wakes the TV, even at night. To avoid that, use the settings in the [user manual](kodi-tv-user-manual.md#turn-the-tv-off-and-on). LE13 changed some remote key mappings; check them after an upgrade.

## Install: Raspberry Pi OS route

```bash
sudo apt update && sudo apt install kodi kodi-pvr-hts kodi-inputstream-adaptive
# Kodi 21.3 comes from the Raspberry Pi repo (archive.raspberrypi.com), kodi-pvr-hts from Debian
sudo apt install tvheadend      # native 4.3 package from the Raspberry Pi repo, or Docker as on page 6
# then in Kodi point pvr.hts at 127.0.0.1:9982
```

To start Kodi on boot without a desktop, run it as a systemd service for a dedicated user (`kodi --standalone`), or boot to the desktop and autostart it.

### Tested: Pi 4, Pi OS Trixie desktop (labwc), December 2026

Kodi 21.3 and pvr.hts 21.2.6, with TVHeadend on the same Pi ([page 6](06-tvheadend.md#tested-setup-pi-os-trixie-native-package-december-2026)).

1. **Install:** `sudo apt install kodi kodi-pvr-hts`.
2. **Enable the add-on.** Add-ons installed by apt start **disabled**: *Add-ons → My add-ons → PVR clients → Tvheadend HTSP Client → Enable*. Its defaults (host `127.0.0.1`, HTSP port `9982`, no user) already match a TVHeadend whose access entry allows 127.0.0.1. With a TVHeadend user, put the name and password in the add-on's *Configure*. After a few seconds *TV* shows all **39 channels** with their LCN numbers.
3. **Audio: start Kodi with the PulseAudio backend.** With the default PipeWire backend the audio stream never started (`ActiveAE::MakeStream - could not create stream`): there was no sound, and one Kodi thread used 100 % CPU. `kodi --audio-backend=pulseaudio` works through PipeWire's Pulse layer. To make the menu entry use it:

   ```bash
   mkdir -p ~/.local/share/applications
   sed -E 's#^Exec=kodi(.*)$#Exec=kodi --audio-backend=pulseaudio\1#' /usr/share/applications/kodi.desktop \
     > ~/.local/share/applications/kodi.desktop
   ```

4. **Video:** HEVC 1080p50 decodes in hardware (`CDVDVideoCodecDRMPRIME`, the kernel's `rpi-hevc-dec` is busy) at about 6 % CPU for the whole Kodi process. The `FilterOpen ... Function not implemented (-38)` line is the deinterlacer, which progressive channels don't need.

**Kodi hangs when you stop live TV: CMA was full.** Twice, Kodi stayed stuck at `waiting for video thread to exit` after *Stop*, and only killing it helped (`pkill -KILL kodi.bin`). At the same time the decoder logged `Cannot allocate memory (-12)`: the Pi's 512 MB CMA pool, which the HEVC decoder allocates from, had only about 1 MB free, because **wayvnc** (the desktop VNC server, `--gpu`, with a viewer connected) held 382 MB of it. After `sudo systemctl restart wayvnc`, CmaFree went from 33 MB to 425 MB, and the retest passed:

- 6 of 6 live channels across 4 muxes (TVN, Polsat, TVP1, TVN 7, Super Polsat) stopped in about 0.9 s, each with a running TVHeadend subscription.
- Zapping 5 channels in a row without stopping worked, with no `-12` errors in the log.
- Kodi used about 95 MB of CMA while playing (CmaFree stayed at 325–329 MB). Teletext was on (the default).

Check before blaming Kodi:

```bash
grep -i cma /proc/meminfo        # CmaFree should be well above 100 MB before you play video
```

If it is low, disconnect the VNC viewer or restart wayvnc (`sudo systemctl restart wayvnc`). A connected VNC viewer with `--gpu` (set in `/usr/sbin/wayvnc-run.sh`) can take most of the pool again, so don't watch TV in Kodi while someone is connected over VNC.

**HDMI-CEC works.** Kodi's libcec registers `/dev/cec0` (HDMI-0, physical address 4.0.0.0, so TV input 4) as a *Recording Device*. The Samsung answers CEC queries (`cec-ctl -d0 --to 0 --give-device-power-status`: on, vendor Samsung, name "TV"), so Anynet+ is on. Kodi's default for *When the TV is switched off* is *Suspend*, which does nothing on a Pi (the kernel offers no sleep states, `/sys/power/state` is empty), so live TV keeps playing and holds the tuner. Set it to *Stop playback* (see the [user manual](kodi-tv-user-manual.md)). Navigating Kodi with the Samsung remote works.

By default Kodi also powers the TV on and switches its input when it starts, and puts the TV in standby when it exits. With Kodi autostarted, a Pi reboot after a power cut would then wake the TV at night. The [user manual](kodi-tv-user-manual.md#turn-the-tv-off-and-on) turns all of that off and lets [`kodi-cec-watcher`](../scripts/README.md#kodi-cec-watcher) follow the TV instead. Tested with the TV remote: TV on with HDMI 4 starts the last channel, and TV off stops it. With the TV in standby, Kodi starting from scratch sends no wake or input-switch command.

Kodi on Pi OS is mainly built to run full-screen without a desktop (GBM). In a Wayland window it works as described above. For a TV-only Pi, LibreELEC or a console autostart (`kodi --standalone` with `--windowing=gbm`) avoids sharing the GPU and CMA with the desktop.

**Video loops or wobble on live TV** came from TVHeadend polling the tuner every second, which loses packets on this stick. Set the tuner's *Status period* to 8000 ms and turn on *Force old status* ([page 6](06-tvheadend.md#stop-the-tuners-statistics-polling)). Channels without IDR frames, such as TVP2, also need the [patched decoder driver](06-tvheadend.md#fix-the-decoder-driver-rpi-hevc-dec). How it was found, with the playback modes compared, is on the same page.

### Run the TV output at 50 Hz

Polish DVB-T2 channels are 50 fps. With the desktop at 60 Hz, Kodi shows some frames longer than others, and pans and tickers judder. Kodi's *Adjust display refresh rate* setting doesn't work here: Kodi runs as a Wayland window and can't change the output mode. Set the desktop mode instead, now and in kanshi's saved profile (the one Screen Configuration writes):

```bash
wlr-randr --output HDMI-A-1 --mode 1920x1080@50.000000
sed -i 's/mode 1920x1080@60.000/mode 1920x1080@50.000/' ~/.config/kanshi/config
```

### Two HDMI outputs on a Pi 4: desktop and TV at the same time

The Pi 4 has two micro-HDMI ports, and the KMS driver runs both at once: up to 4K30 on each, or 4K60 on HDMI-0 alone (`hdmi_enable_4kp60=1`). Two layouts work:

| Layout | How | Good for | Limits |
|--------|-----|----------|--------|
| **Extended desktop** | labwc spans both outputs (Screen Configuration or `wlr-randr`). Kodi runs in a window: drag it to the TV output and toggle full screen (`\`, or the [blue-key keymap](../scripts/README.md)) | Monitor for work, TV for Kodi | Kodi follows the desktop's refresh rate, so *Adjust display refresh rate* can't switch the TV to 50 Hz (50 fps channels on a 60 Hz desktop judder slightly). Both share the GPU and the CMA pool |
| **Desktop on one port, Kodi on GBM on the other** | Not possible while a compositor owns the DRM device | – | Only one DRM master per GPU. Use VT switching instead (desktop on one VT, `kodi --windowing=gbm` on another), but then only one runs at a time |

Practical choice: extended desktop, with the TV's output set to 1080p50 as in [Run the TV output at 50 Hz](#run-the-tv-output-at-50-hz) (use the TV's output name). Audio goes to whichever HDMI sink PipeWire uses as default; pick the TV's sink in Kodi (*Settings → System → Audio → Audio output device*) or with `wpctl set-default`. CEC works on HDMI-0 and HDMI-1, but Kodi talks to one CEC adapter. Not tested here: only one TV was connected.

## Live TV via TVHeadend: daily use

| Action | Where |
|--------|-------|
| Channels | *TV → Channels*. Number keys or CH+/- on the CEC remote |
| Guide | *TV → Guide*. EPG from the broadcast |
| Record | Guide → programme → *Record*. Series timers also work |
| Timeshift | Pause live TV. TVHeadend buffers it (enable timeshift in TVHeadend's config) |
| Recordings | *TV → Recordings*, stored by TVHeadend |
| TV-like power | [`kodi-cec-watcher`](../scripts/README.md#kodi-cec-watcher): TV on plays the last channel, TV off stops. A reboot never wakes the TV |

## Other add-ons

Add-ons from the **official Kodi repository** are reviewed and safe to install. Third-party repositories are installed from a zip (*Settings → System → Add-ons → Unknown sources* on, then *Add-ons → Install from zip file*).

| Add-on | Source | What it does | Status / notes (December 2026) |
|--------|--------|--------------|-------------------------------|
| **Jellyfin for Kodi** | Kodi Jellyfin repo (`https://kodi.jellyfin.org`) | Syncs Jellyfin libraries into Kodi's database, so they look like local media | Best if Jellyfin is your main library. Can clash with other tools that use Kodi's database |
| **JellyCon** | Same repo | Browses Jellyfin like a streaming add-on, no sync | Easier with several servers or users, slightly slower browsing |
| **YouTube** (`plugin.video.youtube`) | Official Kodi repo | YouTube browsing and playback | Needs your own Google API keys for reliable use |
| **Netflix** (`plugin.video.netflix`, CastagnaIT) | Third-party repo (GitHub) | Netflix in Kodi | **The developer says work is suspended** because Netflix site changes break playback. Where it works, it is limited to SD on some Linux/Android devices. Do not plan around it |
| **Amazon VOD** (`plugin.video.amazon-test`, Sandmann79) | Third-party repo, install from zip | Amazon Prime Video | Needs Widevine. Expect up to HD at best, and logins break from time to time |
| **InputStream Adaptive** + **InputStream Helper** | Official repo / built in on LibreELEC | DASH/HLS playback and Widevine DRM, used by the add-ons above | On LibreELEC 12+, Pi 4 and Pi 5 use a 64-bit Widevine CDM taken from a ChromeOS image. Software decryption only (L3), so no 4K |
| Other third-party services (Disney+, Max, etc.) | Various repos | Unofficial | Fragile, check each one. For subscription services, a cheap Android TV / Google TV stick on another HDMI input is usually the better answer |

Avoid "all-in-one" piracy repositories and builds. They are a legal problem and a common malware source.

## Playing from network shares

### Add a source in Kodi

*Videos → Files → Add videos… → Browse → Add network location*:

| Protocol | Server | Path | Notes |
|----------|--------|------|-------|
| **SMB** (Windows, Samba, most NAS) | `nas` or IP | share name | User/password of the share |
| **NFS** (Linux NAS, Proxmox) | `nas` | export path | Faster, no login. Export must allow the Pi's IP |
| WebDAV / HTTP(S) | URL | path | For remote or web-based storage |
| UPnP / DLNA | auto-discovered | – | Browse only, no library scraping |

Then *Set content* (Movies, TV shows, Music) so Kodi scrapes artwork and metadata, and run *Update library*.

LibreELEC SMB settings: *Settings → Services → SMB client*. Set *Minimum protocol version* to **SMB2** and *Maximum* to **SMB3**. Modern NAS boxes refuse SMB1.

### Mount a share at OS level (for TVHeadend recordings)

Kodi sources are visible only inside Kodi. For TVHeadend to record to a NAS, mount the share in the OS.

LibreELEC (`/storage/.config/system.d/storage-recordings.mount`):

```ini
[Unit]
Description=NAS recordings
Requires=network-online.service
After=network-online.service
Before=kodi.service

[Mount]
What=//nas/recordings
Where=/storage/recordings
Options=username=tv,password=secret,rw,vers=3.0
Type=cifs

[Install]
WantedBy=multi-user.target
```

```bash
systemctl enable storage-recordings.mount && systemctl start storage-recordings.mount
```

The unit file name must match the mount path (`/storage/recordings` → `storage-recordings.mount`). For NFS, use `What=nas:/export/recordings`, `Type=nfs`. On Raspberry Pi OS, use `/etc/fstab` or a systemd mount unit the same way. Then set TVHeadend's DVR path to `/storage/recordings`.

## Checklist

- [ ] LibreELEC flashed, cooler fitted, tuner on an extension
- [ ] TVHeadend: frontend1 only, muxes scanned, services mapped, user created
- [ ] pvr.hts on 127.0.0.1:9982, channels and EPG visible
- [ ] Refresh-rate switching on, 1080p50 whitelisted
- [ ] CEC working with the TV remote
- [ ] Recording path on SSD/NAS
- [ ] Network shares added and scraped
- [ ] Optional: Jellyfin add-on, YouTube, other services

## Sources

- LibreELEC Pi FAQ: <https://wiki.libreelec.tv/raspberry_pi_faq>
- LibreELEC deinterlacing on Pi 5: <https://forum.libreelec.tv/thread/27682-le-nightly-20231031-not-able-to-deinterlace-i25-to-p50-on-raspberry-pi-5/>
- LibreELEC next release (LE13): <https://forum.libreelec.tv/thread/30654-next-libreelec-release/>
- Widevine on Pi 4/5, LE12: <https://forum.libreelec.tv/thread/29798-questions-on-rpi4-5-and-32-64-bit-widevine-libs>
- Jellyfin Kodi clients: <https://jellyfin.org/docs/general/clients/kodi>
- Netflix add-on: <https://github.com/CastagnaIT/plugin.video.netflix>
- Amazon VOD add-on: <https://github.com/Sandmann79/xbmc>
- OSMC Pi 5 status: <https://discourse.osmc.tv/t/support-rpi-5/109596>
