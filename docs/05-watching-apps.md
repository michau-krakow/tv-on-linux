# 5. Apps for watching TV: desktop players and media centers

[← Back to README](../README.md)

There are two ways to watch:

1. **Standalone:** a desktop app opens the tuner directly. Good for testing and for watching at a desk. Nothing else can use the tuner while it runs.
2. **Backend + client:** TVHeadend owns the tuner, and any number of clients (Kodi, VLC, Jellyfin, phones) watch over the network. Good for a TV with a remote, a TV guide and recordings.

## Decoding first: what the host must do

Polish DVB-T2 is **HEVC (H.265) 1080p**. Old DVB-T (MUX-8 while it lasts) is **H.264/MPEG-4**.

| Host | HEVC | H.264 | Notes |
|------|------|-------|-------|
| Raspberry Pi 5 | Hardware | **Software only** (4× Cortex-A76) | Fine at 1080i/p, runs warm. Fit the active cooler |
| Raspberry Pi 4 | Hardware | Hardware | Good all-rounder for TV |
| x86 PC (Intel iGPU, AMD) | Hardware via VA-API on most chips since ~2016 | Hardware | Check `vainfo` |
| Android phones/TV boxes | Hardware on most current SoCs | Hardware | |

### Measured on a Pi 4 (TVN, HEVC 1080p50, mpv 0.40, Pi OS Trixie, desktop on a 1080p60 HDMI TV)

| mpv option | Decoder | mpv CPU | Dropped frames in ~25 s | Verdict |
|------------|---------|:-------:|:-----------------------:|---------|
| `--hwdec=drm --vo=dmabuf-wayland` | `rpi-hevc-dec`, frames handed straight to the compositor | ~0.13 core | 0 | **Use this** |
| `--hwdec=drm --gpu-api=opengl` | `rpi-hevc-dec`, imported into OpenGL | ~0.3 core | 100–400 | Works, but drops many frames |
| `--hwdec=drm` (default `--vo=gpu`) | `rpi-hevc-dec`, mpv picks Vulkan (`waylandvk`) | – | – | **Blue window**: `mapping DRM dmabuf failed` |
| `--hwdec=no` (mpv default) | FFmpeg software | ~1.4 cores | ~25 % of frames | Too slow for 1080p50 |

The Pi HEVC decoder outputs frames in its own tiled layout (`drm_prime[rpi4_8]`, "SAND"). mpv's Vulkan path cannot import it, so you get a blue window and `mapping DRM dmabuf failed` in the log. `--vo=dmabuf-wayland` passes the frames to the Wayland compositor (labwc on Pi OS) untouched, which is the cheapest and smoothest path. Make it the default:

```bash
mkdir -p ~/.config/mpv
printf 'hwdec=drm\nvo=dmabuf-wayland\n' >> ~/.config/mpv/mpv.conf
```

If `dmabuf-wayland` misbehaves with a feature you need, `--hwdec=drm --gpu-api=opengl` is the fallback that still shows a picture, at the cost of dropped frames.

**Known issue: green or frozen picture after a start or a lost packet.** The hardware decoder starts failing on every frame: the picture turns green or repeats old frames, and the log fills with `hevc: frame_post_process: Decode fail`. Joining a channel mid-stream or one lost packet is enough, and it lasts until the next IDR frame, up to about 12 s on TVN ([page 6](06-tvheadend.md#how-it-was-found-december-2026)). It can look permanent if packets keep getting lost. Switching hardware decoding off and on (mpv's `Ctrl+h`, twice) brings the picture back at once. Software decoding did not show this in the tests. During the tests the SoC reached 77–81 °C and `vcgencmd get_throttled` reported `0x80000` (soft temperature limit has been hit), so give a Pi 4 a heatsink or fan if it will run TV for hours.

On a Pi 5, check CPU load with `htop` while a channel plays. Generic builds (Flatpak, other distros) may not use the Pi's HEVC decoder. The Pi HEVC driver was still going through mainline kernel review in 2026, so use Raspberry Pi OS or LibreELEC packages.

## Standalone desktop apps

| App | Install | DVB-T2 | EPG | Recording | Window / fullscreen | Verdict |
|-----|---------|:------:|:---:|:---------:|---------------------|---------|
| **mpv** | `apt install mpv` | Via `dvbv5-zap` pipe or `dvr0` | ❌ | ❌ | Window; `f` toggles fullscreen, `--fs` starts fullscreen | Fastest way to test decoding |
| **ffplay** | part of `ffmpeg` | Via file/pipe | ❌ | ❌ | Window; `f` fullscreen | Quick checks of a recorded `.ts` |
| **VLC** | `apt install vlc` | ✅ via `dvb-t2://` MRL, XSPF playlist, or TVHeadend M3U | Basic (from stream) | ✅ | Window; `f` or double-click fullscreen | Best general player, good for LAN playlists |
| **Kaffeine** (KDE) | `apt install kaffeine` | ✅ via libdvbv5 | ✅ | ✅ scheduled | Full TV app in a window, fullscreen mode | ⚠️ **Dead end (v2.0.19): segfaults when saving a scan.** See below |
| `dvbv5-zap` | `apt install dvb-tools` | ✅ | ❌ | ✅ to `.ts` | – | Tuning and recording engine for the others |
| `w_scan2` | build or distro package | ✅ | ❌ | ❌ | – | Blind scan that writes VLC/zap lists |

### mpv

```bash
# terminal 1: tune and expose the stream on dvr0
dvbv5-zap -a 0 -f 1 -c channels.conf "TVP1 HD" -p
# terminal 2: play it
mpv /dev/dvb/adapter0/dvr0            # add --fs for fullscreen

# or one pipe
dvbv5-zap -a 0 -f 1 -c channels.conf "TVP1 HD" -p -o - | mpv --hwdec=drm --vo=dmabuf-wayland --fs -   # Pi hardware HEVC, see above
```

Changing channel means stopping and re-running `dvbv5-zap` with another name. mpv never tunes the card itself, so this is always **two processes**: a tuner (`dvbv5-zap`) feeding a player (`mpv`). For a single self-tuning app, use VLC below.

### VLC

**VLC is the one standalone app that tunes the card itself** — no separate `dvbv5-zap`. Give it a channel playlist once and it behaves like a TV with a channel list. Four ways to feed it:

```bash
# 0. Convert the channels.conf you already scanned (page 4) into a VLC playlist.
#    One self-tuning entry per service; no w_scan2 build needed. This is the
#    easiest route if dvbv5-scan already works for you.
scripts/conf2vlc.sh channels.conf > channels.m3u && vlc channels.m3u   # -x for .xspf

# 1. A playlist from a blind scan (w_scan2, NOT the old w_scan: only w_scan2 tunes DVB-T2).
#    w_scan2 is not in the Debian/Pi OS repos — build it (see page 4).
w_scan2 -ft -c PL -L > channels.xspf && vlc channels.xspf

# 2. Direct tuning (VLC 3.x syntax, check `vlc -H` for the dvb options in your version)
vlc "dvb-t2://frequency=482000000" --dvb-adapter=0 --dvb-device=1 --dvb-bandwidth=8

# 3. From TVHeadend over the LAN (best once TVHeadend runs)
vlc "http://<tvh-host>:9981/playlist/channels"
```

VLC hotkeys: `f` fullscreen, `n`/`p` next/previous playlist item, `e` frame step, `Ctrl+R` open recording. In fullscreen, the playlist behaves like a channel list.

### Kaffeine — broken, avoid for now

> **Dead end (Kaffeine 2.0.19).** Kaffeine detects both frontends, scans DVB-T2 correctly and finds the channels — but **segfaults the moment you add more than one channel from the scan results and click OK** (`Naruszenie ochrony pamięci` / "segmentation fault"). This is a confirmed upstream bug reproduced on Arch, Manjaro, Flatpak and Raspberry Pi OS, not a local misconfiguration; a scanned channel with `AudioPid = -1` (e.g. a not-yet-broadcasting placeholder) is the suspected trigger.
>
> **Workarounds:** add channels **one at a time** (a single add saves fine), or deselect placeholder / no-audio channels before clicking OK. Channels are stored in an SQLite database at `~/.local/share/kaffeine/sqlite.db` (no plain-text `channels.dvb` anymore), so there is no clean external import — hand-editing the DB is how you get the bad PID that crashes it in the first place.
>
> Since `dvbv5-scan` + VLC already give a working, self-tuning setup, Kaffeine is not worth the fight today. Revisit it after a fixed release (post-2.0.19).

When it works, Kaffeine is the most complete desktop TV app: channel list, EPG, scheduled recording and timeshift, all on libdvbv5. Setup is **Television → Configure Television**, pick the adapter and frontend1 (Sony CXD2837ER), choose a source (or "autoscan"), then **Channels → Start scan**. It is a KDE app and pulls in a lot of KDE libraries on Raspberry Pi OS.

## Media centers and backends

| Software | Role | DVB-T2 | EPG | Recording | Clients | Verdict |
|----------|------|:------:|:---:|:---------:|---------|---------|
| **Kodi + TVHeadend (pvr.hts)** | Client + backend | ✅ | ✅ EIT | ✅ | Kodi, VLC, browsers, apps | **Recommended.** Mature, local, CEC remote |
| Kodi + IPTV Simple Client | Client reading M3U + XMLTV | ✅ (via TVH) | ✅ | ❌ from Kodi | Kodi | Fallback only |
| MythTV | Backend + frontend | ✅ | ✅ | ✅ | MythFrontend, Kodi `pvr.mythtv` | Powerful, heavier to set up |
| VDR | Backend | ✅ | ✅ | ✅ | Kodi `pvr.vdr.vnsi` | Classic, plugin-based, more manual |
| DVBLink / TVMosaic | Closed-source backend | – | – | – | Kodi `pvr.dvblink` | Not recommended; largely abandoned |
| **Jellyfin Live TV** | Media server on top of TVHeadend | ✅ (via TVH) | ✅ | ✅ | Browser, phone, TV apps | Good for phones and browsers. Needs a transcoding host |
| Plex Live TV | Media server | HDHomeRun only | ✅ | ✅ (Plex Pass) | Plex apps | Not usable with a USB stick without a bridge |

**Jellyfin** does not talk to DVB adapters itself. It supports HDHomeRun and M3U tuners, so it always sits on top of TVHeadend (plugin, or M3U + XMLTV). A Pi 5 has no hardware video encoder, so run Jellyfin on a bigger machine (e.g. Proxmox) if clients need HEVC→H.264 transcoding.

## Which to use

| Goal | Use |
|------|-----|
| Prove the tuner and decoding work | `dvbv5-zap` + `mpv` |
| Watch at a desk in one self-tuning app | VLC with a channel playlist (Kaffeine is broken — see above) |
| TV on the big screen with a remote and a guide | Kodi + TVHeadend ([pages 6](06-tvheadend.md) and [7](07-kodi-deployment.md)) |
| TV in a browser or Jellyfin app | Jellyfin on a server, reading TVHeadend |
| TV on a phone | Kodi for Android or VLC with the TVHeadend playlist ([page 8](08-android.md)) |

## Sources

- Jeff Geerling, Pi 5 4K tests: <https://www.jeffgeerling.com/blog/2024/can-raspberry-pi-5-handle-4k/>
- LibreELEC: Pi 5 "will never hardware decode H264": <https://forum.libreelec.tv/thread/29923-rpi5-heating-and-iptv-playback-experience-severe-stuttering/>
- Pi HEVC driver review, LKML March 2026: <https://lkml.iu.edu/hypermail/linux/kernel/2603.0/12479.html>
- Jellyfin Live TV: <https://jellyfin.org/docs/general/server/live-tv/index.html>
- Kaffeine crash on multi-channel save (KDE Bug 501825 / 505497, Debian #1110405): <https://bugs.debian.org/cgi-bin/bugreport.cgi?bug=1110405>
- Kaffeine channel storage in `sqlite.db`: <https://sites.google.com/site/mtrons/linux-dvb/kaffeine>
