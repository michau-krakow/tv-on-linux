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

On a Pi 5, check CPU load with `htop` while a channel plays. Generic builds (Flatpak, other distros) may not use the Pi's HEVC decoder. The Pi HEVC driver was still going through mainline kernel review in 2026, so use Raspberry Pi OS or LibreELEC packages.

## Standalone desktop apps

| App | Install | DVB-T2 | EPG | Recording | Window / fullscreen | Verdict |
|-----|---------|:------:|:---:|:---------:|---------------------|---------|
| **mpv** | `apt install mpv` | Via `dvbv5-zap` pipe or `dvr0` | ❌ | ❌ | Window; `f` toggles fullscreen, `--fs` starts fullscreen | Fastest way to test decoding |
| **ffplay** | part of `ffmpeg` | Via file/pipe | ❌ | ❌ | Window; `f` fullscreen | Quick checks of a recorded `.ts` |
| **VLC** | `apt install vlc` | ✅ via `dvb-t2://` MRL, XSPF playlist, or TVHeadend M3U | Basic (from stream) | ✅ | Window; `f` or double-click fullscreen | Best general player, good for LAN playlists |
| **Kaffeine** (KDE) | `apt install kaffeine` | ✅ via libdvbv5 | ✅ | ✅ scheduled | Full TV app in a window, fullscreen mode | Closest to a "TV set" on the desktop |
| `dvbv5-zap` | `apt install dvb-tools` | ✅ | ❌ | ✅ to `.ts` | – | Tuning and recording engine for the others |
| `w_scan2` | build or distro package | ✅ | ❌ | ❌ | – | Blind scan that writes VLC/zap lists |

### mpv

```bash
# terminal 1: tune and expose the stream on dvr0
dvbv5-zap -a 0 -f 1 -c channels.conf "TVP1 HD" -p
# terminal 2: play it
mpv /dev/dvb/adapter0/dvr0            # add --fs for fullscreen

# or one pipe
dvbv5-zap -a 0 -f 1 -c channels.conf "TVP1 HD" -p -o - | mpv --fs -
```

Changing channel means stopping and re-running `dvbv5-zap` with another name.

### VLC

Three ways to feed it:

```bash
# 1. A playlist from a blind scan
w_scan2 -ft -c PL -L > channels.xspf && vlc channels.xspf

# 2. Direct tuning (VLC 3.x syntax, check `vlc -H` for the dvb options in your version)
vlc "dvb-t2://frequency=482000000" --dvb-adapter=0 --dvb-device=1 --dvb-bandwidth=8

# 3. From TVHeadend over the LAN (best once TVHeadend runs)
vlc "http://<tvh-host>:9981/playlist/channels"
```

VLC hotkeys: `f` fullscreen, `n`/`p` next/previous playlist item, `e` frame step, `Ctrl+R` open recording. In fullscreen, the playlist behaves like a channel list.

### Kaffeine

Kaffeine is the most complete desktop TV app: channel list, EPG, scheduled recording and timeshift. Open **Television → Configure Television**, pick the adapter and frontend1 (Sony CXD2837ER), choose a source (or "autoscan"), then **Channels → Start scan**. It uses libdvbv5, the same library as `dvbv5-scan`. Kaffeine is a KDE app; it runs on Raspberry Pi OS but pulls in a lot of KDE libraries.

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
| Watch at a desk, keyboard and mouse | VLC or Kaffeine |
| TV on the big screen with a remote and a guide | Kodi + TVHeadend ([pages 6](06-tvheadend.md) and [7](07-kodi-deployment.md)) |
| TV in a browser or Jellyfin app | Jellyfin on a server, reading TVHeadend |
| TV on a phone | Kodi for Android or VLC with the TVHeadend playlist ([page 8](08-android.md)) |

## Sources

- Jeff Geerling, Pi 5 4K tests: <https://www.jeffgeerling.com/blog/2024/can-raspberry-pi-5-handle-4k/>
- LibreELEC: Pi 5 "will never hardware decode H264": <https://forum.libreelec.tv/thread/29923-rpi5-heating-and-iptv-playback-experience-severe-stuttering/>
- Pi HEVC driver review, LKML March 2026: <https://lkml.iu.edu/hypermail/linux/kernel/2603.0/12479.html>
- Jellyfin Live TV: <https://jellyfin.org/docs/general/server/live-tv/index.html>
