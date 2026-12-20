# 6. TVHeadend: review and setup

[← Back to README](../README.md)

## What it is

TVHeadend is a free, open-source TV streaming server and recorder for Linux. It owns the tuner and turns it into a network service:

- **Scanning:** keeps networks, muxes and services, and rescans when broadcasters change things
- **Channels:** maps services to a channel list with numbers, logos and tags
- **EPG:** reads the programme guide from the broadcast (EIT), no internet needed. XMLTV grabbers are optional
- **Recording (DVR):** scheduled, series and timeshift, to local disk or NAS
- **Streaming:** HTSP (port 9982) for Kodi and HTSP apps, HTTP (port 9981) for M3U playlists, browsers and VLC, plus an optional SAT>IP server
- **Users:** per-user access rights, streaming and recording profiles, optional transcoding

## Review

| Strength | Weakness |
|----------|----------|
| Fully local, no account, no cloud | Web UI is dense and dated |
| One tuner, many viewers on the same mux, near-zero CPU (pass-through) | One tuner = one mux at a time |
| Excellent Kodi integration via pvr.hts | Release numbering is confusing (4.3 "development" builds are the ones everyone uses) |
| EPG from the air, works offline | Built-in transcoding is CPU-only on a Pi; avoid it |
| Docker image, LibreELEC add-on, distro packages | Docker needs host networking for SAT>IP/discovery |

**Verdict:** the standard choice for DVB on Linux, and the right backend for a Pi + Kodi setup.

## Where to run it

| Option | How | Best for |
|--------|-----|----------|
| **LibreELEC add-on** | Add-ons → LibreELEC repo → Services → *Tvheadend Server 4.3* | One Pi that does everything (recommended) |
| **Docker** on Pi OS / server | `lscr.io/linuxserver/tvheadend` (amd64 and arm64) | A Pi or server that runs other services too |
| **Native package** | Raspberry Pi OS Trixie: `sudo apt install tvheadend` (4.3 from the Raspberry Pi repo). Debian/Ubuntu: tvheadend.org packages | Pi OS desktop or bare-metal Debian/Ubuntu |
| **Proxmox** | USB passthrough to a VM (simplest), or bind-mount `/dev/dvb` into a privileged LXC | Central server. The host kernel must have `dvb_usb_rtl28xxu` loaded for LXC |

### Docker compose

```yaml
services:
  tvheadend:
    image: lscr.io/linuxserver/tvheadend:latest
    container_name: tvheadend
    network_mode: host          # needed for SAT>IP / HDHomeRun discovery (UDP 1900 multicast)
    environment:
      - PUID=1000
      - PGID=44                 # group "video" on the host: getent group video
      - TZ=Europe/Warsaw
    volumes:
      - ./config:/config
      - /srv/recordings:/recordings
    devices:
      - /dev/dvb:/dev/dvb
    restart: unless-stopped
```

Without host networking, publish `9981:9981` and `9982:9982`.

## First-time configuration

Open `http://<host>:9981`. The setup wizard works, but these are the steps that matter.

1. **Configuration → General → Base:** set the UI level to **Expert** so all the tabs show.
2. **Configuration → DVB Inputs → TV adapters:**
   - Enable **Sony CXD2837ER DVB-T/T2/C** (frontend1).
   - **Disable Realtek RTL2832 (DVB-T)** (frontend0). Both share one tuner; if both are enabled, TVHeadend may pick the wrong one.
   - Assign the enabled frontend to a network (next step).
3. **Configuration → DVB Inputs → Networks → Add → DVB-T Network:**
   - Name, for example `DVB-T PL`.
   - *Pre-defined muxes:* pick your region if one is listed, but these lists can be out of date. Adding your own muxes is more reliable.
4. **Configuration → DVB Inputs → Muxes → Add**, one per local frequency found on [page 4](04-frequency-scanning.md):
   - Delivery system **DVB-T2** (or DVB-T for an old MUX-8), frequency in Hz (e.g. `482000000`), bandwidth **8 MHz** (7 MHz for VHF band III), PLP ID `0`. Leave the rest on AUTO.
5. **Scan:** TVHeadend scans new muxes automatically. Watch **Status → Stream** and the mux list. *Scan result* should be OK.
6. **Configuration → DVB Inputs → Services → Map all services** (tick "include encrypted" off). This creates the channels.
7. **Configuration → Channel / EPG:** tidy channel numbers and names. Under **EPG Grabber Modules**, keep the over-the-air EIT grabber enabled.
8. **Configuration → Users:** create a user for Kodi (or use an access entry for your LAN subnet) with streaming, recording and HTSP rights. Add a password entry.
9. **Configuration → Recording → Digital Video Recorder Profiles:** set the recording path (USB SSD or a NAS mount).

## Watching

| Client | Address |
|--------|---------|
| Kodi (pvr.hts) | host `<tvh-host>`, HTSP port `9982`, user/password from step 8 |
| VLC / mpv, M3U of all channels | `http://<tvh-host>:9981/playlist/channels` |
| One channel by name | `http://<tvh-host>:9981/stream/channelname/<name>` |
| Browser | web UI → EPG → play icon |
| Jellyfin | TVHeadend plugin, or M3U + XMLTV `http://<tvh-host>:9981/xmltv/channels` |

## Tips

- One tuner can serve **every channel on the same mux** to many viewers. A recording keeps the tuner on its mux until it ends.
- Keep the stream profile on **pass** (no transcoding) on a Pi.
- Polish DVB-T2 is unencrypted free-to-air, so no CAM or descrambler is needed.
- If services disappear after a broadcaster change, rescan the mux (Muxes → select → *Force scan*).
- Monitor signal in **Status → Stream** (SNR, BER, unc). The "signal" column has the same meaningless value as `dvbv5-zap` on cxd2841er.

## Sources

- TVHeadend: <https://tvheadend.org/>
- linuxserver image: <https://docs.linuxserver.io/images/docker-tvheadend/>
- Jellyfin + TVHeadend: <https://headendarr.github.io/Headendarr/configuration/connectivity/jellyfin/>
