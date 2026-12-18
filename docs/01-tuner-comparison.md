# 1. Choosing a DVB-T2 USB tuner

[← Back to README](../README.md)

## What is inside a DVB stick

A DVB USB stick is usually two or three chips, and each one matters:

| Role | What it does | Examples |
|------|--------------|----------|
| **RF tuner** | Picks the frequency and converts the RF to IF | R820T, R828D, FC0012, FC0013, E4000, Si2157, Si2141 |
| **Demodulator** | Turns the IF into a digital transport stream. **This decides DVB-T vs DVB-T2.** | RTL2832U (T only), Sony CXD2837ER / CXD2841ER, Panasonic MN88472 / MN88473, Silicon Labs Si2168 |
| **USB bridge** | Talks to the host. Often built into the RTL2832 | RTL2832U / RTL2832P, em28xx, Cypress FX2 |

The RTL2832P is an RTL2832U variant with an extra transport-stream input, so a second demodulator can be attached for DVB-T2.

### Architectures and what they can do

| Combination | DVB-T | DVB-T2 | DVB-C | FM / DAB (SDR) | Notes |
|-------------|:-----:|:------:|:-----:|:--------------:|-------|
| RTL2832U + FC0012 / FC0013 / E4000 / R820T | ✅ | ❌ | ❌ | ✅ | Classic "RTL-SDR" stick. DVB-T only |
| RTL2832U + R828D (nothing else) | ✅ | ❌ | ❌ | ✅ | R828D alone does **not** mean T2 (e.g. RTL-SDR Blog V4) |
| RTL2832P + R828D + **CXD2837ER** | ✅ | ✅ | ✅ | ✅ | Astrometa 2018+, Rebel KOM1060. No firmware needed |
| RTL2832P + R828D + **MN88473** | ✅ | ✅ | ✅ | ✅ | Older Astrometa. Needs a firmware file on Linux |
| RTL2832P + R828D + **MN88472** | ✅ | ✅ | ✅ | ✅ | Some older T2 sticks |
| Si2168 + Si2157 / Si2141 | ✅ | ✅ | ✅ | ❌ | MyGica T230 / T230C (not available on market), Hauppauge WinTV-dualHD (em28xx bridge). Very solid on Linux |

**Rule of thumb:** if a listing says "DVB-T2" but names no demodulator, treat it as suspect until you see `lsusb` and `dmesg` output.

## Comparison of sticks (checked December 2026)

| Tuner | Chips and USB ID | Linux | AndroidDvbDriver | Tuners | Availability / price |
|-------|------------------|-------|------------------|:------:|----------------------|
| **Rebel KOM1060** (EAN 5901890066310) | RTL2832P + R828D + CXD2837ER, `15f4:0131` (confirmed on a real unit) | ✅ mainline `rtl28xxu` | ✅ whitelisted | 1 | ~160 zł new in Poland (Allegro, Empik) |
| Generic "Astrometa DVB-T2" | Same as above, `15f4:0131` | ✅ | ✅ | 1 | AliExpress/eBay, batch can vary (MN88473 vs CXD2837ER) |
| MyGica T230C (original) | Si2168 + Si2141, `0572:c689` | ✅ `dvbsky` | ✅ explicitly | 1 | Hard to find new |
| MyGica T230C v2 / Lite / T230A | `0572:c68a`, `c699`, `c69a`, `689a` | ✅ `dvbsky` | ❌ IDs not whitelisted | 1 | Often what ships as "T230C" today |
| MyGica T230 (original) | Si2168 + Si2157, `0572:c688` | ✅ | ✅ | 1 | Mostly sold out |
| GoTView MasterHD 3 | RTL2832P + R828D, `5654:ca42` | ✅ `rtl28xxu` | ✅ | 1 | No EU seller found |
| Hauppauge WinTV-dualHD | em28xx + 2× Si2168/Si2157, `2040:0265`, `2040:8265` | ✅ | ❌ | **2** | ~€70. Best pick for a Linux-only TVHeadend box |
| Geniatech / MyGica PT362 (USB-C) | Not established | ? | ❌ (open requests) | 1 | Works with vendor's Android app only |
| Unbranded "DVB-T2 HD" sticks | Usually unknown | ? | ? | 1 | Avoid unless the demod is named |

## How to choose

| If you want… | Pick |
|--------------|------|
| One stick for Linux **and** Android | Astrometa-family `15f4:0131` (e.g. Rebel KOM1060), or an original T230C `0572:c689` |
| Linux / TVHeadend only, watch one mux while recording another | Hauppauge WinTV-dualHD (two tuners) |
| Cheapest working T2 on Linux | Astrometa clone, check the batch |
| FM / DAB+ radio too | Anything RTL2832-based (it doubles as an RTL-SDR) |

One tuner can deliver all channels on **one multiplex** at the same time. Two channels on two different muxes need two tuners.

## Check before you buy

Ask the seller, or check on arrival (most EU shops give 14 days to return):

1. **USB ID** (`lsusb`, or Windows Device Manager → Hardware IDs). It should match a whitelisted ID above.
2. **Demodulator chip**, from a board photo or `dmesg`.
3. **Tuner chip** (R828D, Si2157, …).
4. Has the seller tested the exact batch with DVB-T2 HEVC?

On arrival:

```bash
lsusb
sudo dmesg | grep -iE 'rtl28|cxd|mn8847|si21|r82|dvb'
dvb-fe-tool -a 0 -f 0
dvb-fe-tool -a 0 -f 1
```

## Other things that matter

- **DVB-T2 reception and HEVC decoding are separate.** The stick only delivers the transport stream. The host (Pi, PC, phone) has to decode HEVC.
- **Antenna.** The bundled telescopic antenna is often not enough for 256-QAM DVB-T2. Use the house antenna on coax. The stick cannot power an active (amplified) antenna. A TV or set-top box may have been doing that.
- **Connector.** Many sticks use a small MCX or "Belling-Lee mini" socket, so you need an adapter to standard Belling-Lee (IEC) coax.
- **Distro kernels.** Some third-party ARM kernels (e.g. a DietPi/Armbian 6.18 build in 2026) shipped without DVB USB modules. Raspberry Pi OS, LibreELEC and stock Debian/Ubuntu kernels include them.

## Sources

- AndroidDvbDriver device list: <https://github.com/signalwareltd/AndroidDvbDriver>
- Linux `rtl28xxu.c`, `dvbsky.c`, `em28xx-cards.c` in the kernel tree
- DVBSky card list: <https://dri.freedesktop.org/docs/drm/admin-guide/media/dvb-usb-dvbsky-cardlist.html>
- CXD2837ER support patch (2018): <https://www.mail-archive.com/linux-media@vger.kernel.org/msg135303.html>
- LibreELEC forum, 15f4:0131 tested: <https://forum.libreelec.tv/thread/26515-tested-dvb-multimedia-usb-adapter-with-dvb-t2-dvb-c-dab-sdr-rtl2832p/>
- linux-hardware.org, 15f4:0131: <https://linux-hardware.org/index.php?id=usb%3A15f4-0131>
- Armbian, DVB modules missing: <https://forum.armbian.com/topic/60535-orange-pi-zero-3-sunxi64-current-dvb-usb-modules-missing-since-kernel-618x-branch-2605-rtl2832p-dongle-no-longer-works/>

Prices and stock change quickly. They were checked on 15 December 2026.
