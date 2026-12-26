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
   - On the Sony frontend set **Status period** to **8000** ms (default 1000) and turn on **Force old status**. On this stick the default polling loses packets and makes Kodi loop video; see [below](#stop-the-tuners-statistics-polling).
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

### Stop the tuner's statistics polling

**Do this on the Astrometa stick, right after enabling the frontend.** TVHeadend reads the tuner's signal statistics every *Status period* (default 1000 ms). On this stick each full statistics read can lose a TS packet. Each lost packet on the video makes the Pi 4's hardware decoder fail until the next IDR frame, up to 12 s on TVN and for good on TVP2, so Kodi shows video loops while the sound plays on.

On the Sony frontend (**Configuration → DVB Inputs → TV adapters → Sony CXD2837ER : DVB-T #1**) set both:

- **Status period = 8000** ms. That's the longest TVHeadend allows: it clamps the value to 250–8000 ms (`MINMAX(lfe_status_period, 250, 8000)` in `linuxdvb_frontend.c`). Larger values are accepted and saved, but still mean 8 s.
- **Force old status = on.** TVHeadend then asks for each value with the old ioctls (`FE_READ_SNR`, `FE_READ_BER` and so on). The `cxd2841er` driver doesn't implement them, so they fail at once without touching the chip, and TVHeadend stops asking. Only the cheap lock check is left.

```bash
curl -s http://127.0.0.1:9981/api/idnode/save --data-urlencode 'node={"uuid":"<sony-dvbt-uuid>","status_period":8000,"old_status":true}'
```

The cost: TVHeadend's **Status → Stream** and Kodi's signal display show no signal or SNR any more. Lock detection and tuning work as before. To check the signal, use `dvbv5-zap … -m` with TVHeadend stopped ([page 4](04-frequency-scanning.md)).

| TVN or TVP2 through TVHeadend | Full statistics reads | Video packet gaps | What you see in Kodi |
|---|---|---|---|
| Status period 1000 ms | every 1 s | ~2/min, plus ~13 damaged packets/min on the mux | Loops every 1–2 min, sometimes wobble for seconds |
| Status period 10000, 30000 or 60000 ms (all really 8000) | every 8 s | 0.47–0.64/min (TVN, 109 min); 0.5/min (TVP2, 10 min) | On TVN short loops; on TVP2 unwatchable |
| **8000 ms + Force old status** | none | 0 in 15 min (TVP2, 26 December 2026) | Not watched in Kodi yet; the 15 min recording, hardware-decoded, had 0 failed and 0 repeated frames |
| `dvbv5-zap`, TVHeadend stopped | none | 0 in 5½ min | Clean |

#### Which reads lose packets (tested without TVHeadend)

`dvbv5-zap` recorded TVP1 while [`fe-stats-poll.py`](../scripts/fe-stats-poll.py) read the tuner, and [`ts-gap-watch.py`](../scripts/ts-gap-watch.py) logged every packet gap with its time. Blocks of 2½ minutes alternated, so changing reception affected all of them alike:

| Reads during recording | Time | Packet gaps | Damaged packets |
|---|---|---|---|
| None | 10 min | 0 | 0 |
| Full statistics (SNR, signal, error counters) every 1 s | 10 min, 600 reads | 15 | 0 |
| Lock status only, every 1 s | 7½ min, 450 reads | 0 | 0 |
| Full statistics every 30 s | 20 min, 40 reads | 0 | 0 |

- **Full statistics are the problem:** each full read has about a 1 in 40 chance of losing a packet. Every gap came 0.04–0.4 s after a read.
- **Lock status is harmless:** reading only the lock status never lost a packet. The kernel's own frontend thread does this every 200 ms anyway.
- **Not a reception effect:** C/N was 23–28 dB, rising after the antenna was refitted halfway through. A block recorded while the antenna was being refitted was left out.

#### Finding the 8 s reads (ftrace, December 2026)

At a 60 s status period TVP2 still lost about one video packet every 2 minutes, and the gaps were exact multiples of 8 s apart (224.01, 16.00, 88.02 and 119.97 s). The kernel's function tracer shows who touches the chip, at no cost to the stream:

```bash
T=/sys/kernel/tracing
echo function | sudo tee $T/current_tracer
printf '%s\n' cxd2841er_get_frontend cxd2841er_read_status_tc dvb_frontend_do_ioctl | sudo tee $T/set_ftrace_filter
echo 1 | sudo tee $T/tracing_on; sleep 60; echo 0 | sudo tee $T/tracing_on
sudo grep -v '^#' $T/trace | awk '{print $1, $(NF-1)}' | sed -E 's/-[0-9]+ / /' | sort | uniq -c
echo nop | sudo tee $T/current_tracer
```

In 5 minutes TVHeadend's timer thread (`tvh:mtimer`) called `cxd2841er_get_frontend`, the full statistics read, 37 times, every 8.000 s. With *Force old status* on it called it 0 times in 3 minutes. The kernel's frontend thread (`kdvb-ad-0-fe-1`) calls only the lock check, every 200 ms, plus one full read after each tune.

#### TVP2 never recovers: it sends no IDR frames (December 2026)

TVP2 (482 MHz) stayed broken after a lost packet until the channel was changed. In a 3-minute recording of TVP2 there was one video packet gap, at 37.8 s:

- **Keyframes:** 174 CRA keyframes, one every 0.96 s, and **no IDR frames at all**. TVN sends IDRs 0.04–12 s apart.
- **Hardware decoding:** wrong from the gap to the end of the recording, 142.8 s. 7,134 frames were exact copies of earlier frames.
- **Software decoding:** recovered within a fraction of a second.
- **Joining mid-stream** was fine: the hardware decoder was wrong for only 0.2 s at the start.

So the Pi's hardware HEVC path recovers from a mid-stream loss only at an IDR frame, which empties the decoder's stored reference frames. An HEVC keyframe comes in two kinds: an IDR is a hard reset, while a CRA lets the few frames right after it still refer to frames before it. Both are valid, and broadcasters choose. A correct decoder recovers at either; software decoding does, and so does the hardware path right after a channel change, when nothing is stored yet.

Reception errors can't be avoided completely. The cause is a bug in the decoder driver, which the next section fixes.

### Fix the decoder driver (rpi-hevc-dec)

The Pi's HEVC decoding runs in three layers. Kodi (`CDVDVideoCodecDRMPRIME`) calls FFmpeg's HEVC decoder from the system `libavcodec61`. FFmpeg parses the stream, keeps the list of stored reference frames, and hands each frame to the kernel driver `rpi-hevc-dec` through the V4L2 request API (the `drm` hwaccel). The driver runs the hardware in two phases: phase 1 reads the compressed data, and phase 2 builds the picture from it and the reference frames.

**Nothing to configure.** The driver has two module parameters, `debug` and `video_nr`, and no V4L2 control for errors. FFmpeg's HEVC decoder has no recovery option, and its generic flags changed nothing on the TVP2 recording (hardware decoding, first 60 s, gap at 37.8 s):

| FFmpeg options | Failed frames | Repeated frames |
|---|---|---|
| Default, as Kodi uses it | 1,111 | 1,101, from 38.0 s to the end |
| `-flags2 +showall`, `-flags +output_corrupt` or `-err_detect ignore_err` | 1,110–1,111 | 1,101 |
| All of them, plus `-threads 1` | same | same |

Kodi can't pass FFmpeg options anyway.

**The bug, found with driver debug level 2 and a trace of the V4L2 buffers:**

1. The damaged frame fails in phase 1. That's the only error the driver logs (`phase1_cb: Post wait: 0xffffffff`).
2. Its error path, `phase2_err_claimed()`, **zeroes the frame's slot**: no picture, no motion vectors.
3. The next frame refers to that slot. `find_slot()` falls back to the nearest valid slot, but it searches only this frame's own reference list. Once every slot in it is zeroed, or the motion-vector slot is, the frame fails with no log message, and its slot is zeroed too.
4. At a CRA keyframe FFmpeg still lists the old frames, which are kept for the leading pictures. They're all zeroed, so even the keyframe fails, and the chain never ends. At an IDR (or after an *end of sequence*) FFmpeg sends an empty list. The driver then falls back to the frame's own slot, and decoding recovers.

The V4L2 trace showed 112 capture buffers returned with the error flag in 40 s, after one logged error. The missing references at a channel change are a different case: the driver substitutes for them and recovers.

**The fix:** [`rpi-hevc-dec-keep-failed-refs.patch`](../scripts/rpi-hevc-dec-keep-failed-refs.patch), 19 lines in `hevc_d_h265.c`.
- **A failed frame keeps its slot.** The buffer holds a stale picture, which works as a reference; software decoders conceal errors the same way.
- **A last resort in `find_slot()`:** with no valid slot left, it uses the frame being decoded.

Tested 26 December 2026 on the TVP2 recording, hardware decoding, compared frame by frame with software decoding:

| Driver | Failed frames | Repeated frames | Wrong picture after the gap |
|---|---|---|---|
| Stock, first 60 s | 1,111 | 1,101 | 22 s, to the end of the clip |
| Patched, first 60 s | 1 | 0 | **0.76 s** (37.82–38.58 s), then identical to software decoding |
| Patched, whole 181 s | 2 | 0 | the same; stock was wrong for 142.8 s |

[`rpi-hevc-dec-fix.sh`](../scripts/rpi-hevc-dec-fix.sh) downloads the driver source at the running kernel's commit (from its Debian changelog), applies the patch and builds the module. It needs `linux-headers-rpi-v8`, which Pi OS installs.

```bash
scripts/rpi-hevc-dec-fix.sh load       # until the next reboot (stop Kodi first)
scripts/rpi-hevc-dec-fix.sh install    # every boot, from /lib/modules/<kernel>/updates
scripts/rpi-hevc-dec-fix.sh uninstall  # back to the stock driver
```

- **After a kernel upgrade,** run `install` again. The new kernel loads its stock driver until you do.
- **The kernel is marked tainted** (`loading out-of-tree module taints kernel`). That's harmless, but say so in bug reports.
- **The FFmpeg alternative:** the V4L2 hwaccel (`v4l2_req_hevc_vx.c`) could send an empty reference list for keyframes, or act as if an *end of sequence* came after a failed frame. That means rebuilding all of `libavcodec61`, which Kodi and mpv share, so the driver is the better place.

#### How it was found (December 2026)

It looked like reception for a long time, so this is the short version, to save the detour next time.

1. **Kodi's log** tied each loop to TVHeadend's `Continuity counter error` on the video PID, followed by `[hevc] Could not find ref with POC …` and `frame_post_process: Decode fail`.
2. **All muxes lost 10–20 packets a minute** at 22–27 dB SNR (`scripts/tvh-mux-errors.py`). That pointed at the antenna, but moving the stick away from the Pi changed nothing, and the other receivers on the same splitter, including a set-top box that used this cable for years, were fine.
3. **Hardware against software decoding, frame by frame** (`-f framemd5`) on a recording: after a gap the hardware outputs a stale picture 14–22 frames old, and stays wrong until the next IDR frame (TVN: CRA every 0.48 s, but IDR only every 0.04–12 s). Software recovers at the next CRA. Larger decoder buffers (`--hwdec-extra-frames=32`) and FFmpeg's error flags changed nothing.
4. **Four playback paths on TVN** settled it:

   | Mode | Path | How it played |
   |---|---|---|
   | 1 | TVHeadend → mpv, hardware decoding | Worst: loops and wobble lasting seconds to a minute |
   | 2 | TVHeadend → mpv, software decoding with the loop filter off | No loops, but "poor signal" smears at each gap, a blockier picture, and video drifting 20 s behind the sound as the Pi throttled at 84 °C |
   | 3 | TVHeadend → ffplay, software decoding | Unwatchable: no video, sound hiccups |
   | 4 | `dvbv5-zap` → mpv, hardware decoding | **Smoothest:** no packet loss, no decode failure, sound in sync |

   Modes 1 and 4 share the tuner, antenna and decoder, so TVHeadend was the difference. `dvbv5-zap` stops reading the tuner's statistics once it streams; TVHeadend reads them every second.
5. **A longer status period** cut the gaps but never stopped them, because TVHeadend clamps it to 8 s. ftrace found the 8 s reads, and *Force old status* removed them.
6. **TVP2 never recovered**, which showed that the decoder needs an IDR. An *end of sequence* NAL inserted before a keyframe made it recover there, and the driver source showed why: a failed frame poisons every frame after it.

Lessons:
- **Compare against the direct path first.** Problems through TVHeadend: stop it, run `dvbv5-zap … -o - | mpv --hwdec=drm --vo=dmabuf-wayland -`, and see if they stay.
- **Check that a setting does what it says.** The status period was saved as 60000 but ran at 8000; ftrace showed it in a minute.
- **Software decoding is no way out on a Pi 4:** 1080p50 HEVC decodes at 0.46x real time.
- **The kernel's `rpi-hevc-dec … Missing DPB AUX ent` messages are no gauge:** Kodi logs about 250 a minute even when the picture is clean, and a decode stuck for 3 minutes logged only 6.
- **Test one player at a time:** a second hardware decode while Kodi plays shares the decoder and stutters by itself.

Open points:
- Send the driver patch to Raspberry Pi: the issue, root cause, patch and pull request steps are in [rpi-hevc-dec-patch.md](rpi-hevc-dec-patch.md).
- The patched driver is installed (26 December 2026) but hasn't been watched live in Kodi for long yet.
- A driver fix (`cxd2841er`) would let statistics reads leave the stream alone, so signal values could come back.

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
#    snr is in 1/1000 dB; unc should stay 0, cc near 0 (needs the raised status period above)
```

Measured in a 25 s check: TVN at SNR 22.3 dB, 0 uncorrected blocks, 0 continuity errors (over minutes there were more; see the status period above). mpv got its first frame after 0.8 s (piping from `dvbv5-zap` took about 10 s) and dropped 6 frames in 25 s, all at startup.

### Troubleshooting

Check the tuner first: no lock means nothing downstream can work. **Status → Stream** shows SNR and errors for the active mux. To test with `dvbv5-zap` you must stop TVHeadend, because only one program can use the tuner:

```bash
sudo systemctl stop tvheadend
dvbv5-zap -a 0 -f 1 -c ~/dvb/channels.conf "TTV" -m        # want Lock (0x1f)
# stuck at Sync (0x0f) on muxes that used to lock: reload the driver
sudo modprobe -r dvb_usb_rtl28xxu && sudo modprobe dvb_usb_rtl28xxu
sudo systemctl start tvheadend
```

More in [page 4, troubleshooting](04-frequency-scanning.md#no-picture-check-the-lock-first). Video loops or glitches while the lock is fine: check the [statistics polling](#stop-the-tuners-statistics-polling) first. A mux with *scan result FAIL* while the others are fine is usually reception on that frequency; 490 MHz failed in the morning and scanned OK an hour later.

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
- Monitor signal in **Status → Stream** (SNR, unc, cc). It refreshes once per status period. The "signal" column is as meaningless as in `dvbv5-zap`, and BER stays 0 because `cxd2841er` doesn't report it.

## Sources

- TVHeadend: <https://tvheadend.org/>
- linuxserver image: <https://docs.linuxserver.io/images/docker-tvheadend/>
- Jellyfin + TVHeadend: <https://headendarr.github.io/Headendarr/configuration/connectivity/jellyfin/>
