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

## Tested setup: Pi OS Trixie, native package (December 2026)

What actually worked on the Pi 4 with the KOM1060, including the traps.

### Install

The package asks for an admin username and password. Answer them, or leave both blank and add an access entry yourself (below):

```bash
sudo apt install tvheadend                 # 4.3-2471 from the Raspberry Pi repo
systemctl is-active tvheadend              # active
sudo dpkg-reconfigure tvheadend            # later: set or change the admin account
```

With a blank admin and no access entry, everything answers **401**, even from the Pi itself. A minimal entry that allows only the Pi itself, without a password (enough for Kodi on the same Pi):

```bash
sudo systemctl stop tvheadend
sudo install -d -o hts -g video -m 700 /var/lib/tvheadend/accesscontrol
sudo tee /var/lib/tvheadend/accesscontrol/$(cat /proc/sys/kernel/random/uuid | tr -d -) >/dev/null <<'JSON'
{ "index": 1, "enabled": true, "username": "*", "prefix": "127.0.0.1/32",
  "change": ["change_rights"], "uilevel": -1, "uilevel_nochange": -1,
  "streaming": ["basic", "advanced", "htsp"], "profile": [],
  "dvr": ["basic", "htsp", "all", "all_rw", "failed"], "dvr_config": [],
  "htsp_anonymize": false, "webui": true, "admin": true,
  "conn_limit_type": 0, "conn_limit": 0, "channel_min": 0, "channel_max": 0,
  "channel_tag_exclude": false, "channel_tag": [],
  "comment": "Local access only (this Pi), no password", "wizard": false }
JSON
sudo chown hts:video /var/lib/tvheadend/accesscontrol/* && sudo chmod 600 /var/lib/tvheadend/accesscontrol/*
sudo systemctl start tvheadend
```

To reach it from other devices, add your LAN to `prefix` (for example `127.0.0.1/32,192.168.1.0/24`) or, better, create a user with a password in **Configuration → Users**. Don't open it to `0.0.0.0/0`.

### Configure (web UI or API)

The steps are the same as [First-time configuration](#first-time-configuration). On this stick TVHeadend lists three frontends: **Realtek RTL2832 (DVB-T) #0**, **Sony CXD2837ER : DVB-C #1** and **Sony CXD2837ER : DVB-T #1**. Enable only *Sony … DVB-T #1* (it does DVB-T2) and disable the other two. Muxes used: 474, 482, 490, 506 and 650 MHz, all DVB-T2, 8 MHz, PLP 0.

The same with `curl` against `http://127.0.0.1:9981/api` (UUIDs come from the responses):

```bash
T=http://127.0.0.1:9981/api
curl -s "$T/hardware/tree?uuid=root"                       # adapter UUID, then ?uuid=<adapter> for frontends
NET=$(curl -s "$T/mpegts/network/create" --data-urlencode class=dvb_network_dvbt \
  --data-urlencode 'conf={"networkname":"DVB-T PL"}' | python3 -c 'import json,sys;print(json.load(sys.stdin)["uuid"])')
for f in 474 482 490 506 650; do
  curl -s "$T/mpegts/network/mux_create" --data-urlencode uuid=$NET \
    --data-urlencode "conf={\"delsys\":\"DVB-T2\",\"frequency\":${f}000000,\"bandwidth\":\"8MHz\",\"plp_id\":0}"
done
curl -s "$T/idnode/save" --data-urlencode "node=[{\"uuid\":\"<sony-dvbt-uuid>\",\"enabled\":true,\"networks\":[\"$NET\"]}]"
curl -s "$T/mpegts/mux/grid" | python3 -m json.tool | grep -E '"(name|scan_result|num_svc)"'   # scan_result 1 = OK
```

### Trap: services found, but "Map services" creates no channels

After the first automatic scan every mux said *OK* with the right number of services, yet the mapper ignored almost all of them, and streaming one failed with `No input source available` / `No service enabled`. Cause: TVHeadend only uses a service after it has read that service's **PMT** (its list of audio/video streams), and the first scan had finished without the PMTs. Fix: **Muxes → select all → Force scan** (API: `idnode/save` with `"scan_state":1` on each mux), wait for the scan to finish, then map again. After the second scan the mapper made **39 channels** (numbered by the broadcasters' LCN). With debug logging (Configuration → Debugging, trace `tbl-base`) the PMTs show up as `pmt: Service "…/TVN" PMT … updated`.

The 27 services on 474 MHz marked *encrypted* are a pay package; leave "include encrypted" off.

### Verify that it streams and decodes

TVHeadend does not decode anything itself; it passes the broadcast through. So the check is: does a player get a valid stream from it and decode it in hardware?

```bash
# 1. Record 10 s through TVHeadend and look at the codecs
timeout 12 curl -s "http://127.0.0.1:9981/stream/channelname/TVN?profile=pass" -o tvh-tvn.ts
ffprobe -hide_banner -v error -show_entries stream=codec_type,codec_name,width,height,r_frame_rate -of compact tvh-tvn.ts
#    want: hevc 1920x1080 50/1, eac3 (pol), ac3 (org), dvb_teletext, dvb_subtitle

# 2. Watch it live with Pi hardware decoding (network player, same as from another PC)
mpv --hwdec=drm --vo=dmabuf-wayland "http://127.0.0.1:9981/stream/channelname/TVN?profile=pass"
#    log/terminal: "Using hardware decoding (drm)" and "VO: [dmabuf-wayland]"

# 3. Signal and errors while it plays
curl -s http://127.0.0.1:9981/api/status/inputs | python3 -m json.tool | grep -E '"(stream|snr|unc|cc)"'
#    snr is in 1/1000 dB; unc and cc should stay 0
```

Measured: TVN at SNR 22.3 dB, 0 uncorrected blocks, 0 continuity errors. mpv got its first frame after 0.8 s (piping from `dvbv5-zap` took about 10 s) and dropped 6 frames in 25 s, all at startup.

### Troubleshooting

Check the tuner first: no lock means nothing downstream can work. **Status → Stream** shows SNR and errors for the active mux. To test with `dvbv5-zap` you must stop TVHeadend, because only one program can use the tuner:

```bash
sudo systemctl stop tvheadend
dvbv5-zap -a 0 -f 1 -c ~/dvb/channels.conf "TTV" -m        # want Lock (0x1f)
# stuck at Sync (0x0f) on muxes that used to lock: reload the driver
sudo modprobe -r dvb_usb_rtl28xxu && sudo modprobe dvb_usb_rtl28xxu
sudo systemctl start tvheadend
```

More in [page 4, troubleshooting](04-frequency-scanning.md#no-picture-check-the-lock-first). A mux with *scan result FAIL* while the others are fine is usually reception on that frequency; 490 MHz failed in the morning and scanned OK an hour later.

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
