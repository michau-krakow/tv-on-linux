# 2. Rebel KOM1060 in detail

[← Back to README](../README.md)

The Rebel KOM1060 (made for Lechpol, Poland, EAN 5901890066310) is a rebadged **Astrometa DVB-T2** stick, 2018+ revision.

## Hardware

| Part | Chip | Function |
|------|------|----------|
| USB bridge + DVB-T demod | **Realtek RTL2832P** | USB 2.0 interface, DVB-T demodulator, SDR mode, IR receiver |
| RF tuner | **Rafael Micro R828D** | 42 MHz to 1 GHz tuner (driven by the `r820t` driver) |
| DVB-T/T2/C demod | **Sony CXD2837ER** | DVB-T, DVB-T2 (up to 256-QAM), DVB-C |
| Antenna input |  | standard TV coax  |

Advertised: DVB-T, DVB-T2, DVB-C, FM, DAB/DAB+, H.265/HEVC. HEVC is decoded by the host, not the stick.

### USB identity (confirmed)

```
$ lsusb
ID 15f4:0131 HanfTek Astrometa DVB-T/T2/C FM & DAB receiver [RTL2832P]
```

USB strings report `Manufacturer: astrometadvbt2`, `Product: dvbt2`.

Older `15f4:0131` units used a Panasonic **MN88473** instead of the CXD2837ER. Both share the USB ID, and the driver tells them apart by probing I2C. The MN88473 version needs a firmware file; the CXD2837ER version does not.

## Linux drivers

All in mainline Linux since about 2019, and built as modules in Raspberry Pi OS (`bcm2711_defconfig`, `bcm2712_defconfig`) and LibreELEC.

| Module | Role |
|--------|------|
| `dvb_usb_rtl28xxu` | USB driver, knows `15f4:0131` as "Astrometa DVB-T2" |
| `rtl2832` | RTL2832 demodulator (frontend0) |
| `cxd2841er` | Sony CXD2837ER demodulator (frontend1) |
| `r820t` | R828D tuner |
| `rtl2832_sdr` | SDR interface (`swradio0`) |
| `rc_core` / lirc | IR receiver on the stick |

No firmware is needed for the CXD2837ER version.

```bash
lsmod | grep -E 'rtl28xxu|rtl2832|cxd2841er|r820t'
```

### What a healthy dmesg looks like

```
usb 3-1: New USB device found, idVendor=15f4, idProduct=0131, bcdDevice= 1.00
usb 3-1: dvb_usb_v2: found a 'Astrometa DVB-T2' in warm state
rtl2832 15-0010: Realtek RTL2832 successfully attached
i2c i2c-15: cxd2841er_attach(): attaching CXD2837ER DVB-C/T/T2 frontend
i2c i2c-15: cxd2841er_attach(): chip ID 0xb1 OK.
usb 3-1: DVB: registering adapter 0 frontend 0 (Realtek RTL2832 (DVB-T))...
usb 3-1: DVB: registering adapter 0 frontend 1 (Sony CXD2837ER DVB-T/T2/C demodulator)...
r820t 16-003a: Rafael Micro r820t successfully identified, chip type: R828D
rtl2832_sdr rtl2832_sdr.3.auto: Registered as swradio0
rc rc2: lirc_dev: driver dvb_usb_rtl28xxu registered at minor = 0, raw IR receiver, no transmitter
usb 3-1: dvb_usb_v2: 'Astrometa DVB-T2' successfully initialized and connected
usb 3-1: DVB: adapter 0 frontend 0 frequency 0 out of range (174000000..862000000)
usb 3-1: DVB: adapter 0 frontend 1 frequency 0 out of range (42000000..1002000000)
```

The two "frequency 0 out of range" lines appear once when the device is first opened. They are harmless.

## The two frontends

```
/dev/dvb/adapter0/
├── frontend0   Realtek RTL2832 (DVB-T)            174–862 MHz, DVB-T only
├── frontend1   Sony CXD2837ER DVB-T/T2/C          42–1002 MHz, DVBT / DVBT2 / DVBC
├── demux0
├── dvr0
└── net0
```

Both frontends share the **same R828D tuner**, so only one can be used at a time. Always use **frontend1** (`-a 0 -f 1`) and disable frontend0 in TVHeadend. Frontend1 also covers VHF band I, which frontend0 does not.

```
$ dvb-fe-tool -a 0 -f 1
Device Sony CXD2837ER DVB-T/T2/C demodulator (/dev/dvb/adapter0/frontend1) capabilities:
     CAN_2G_MODULATION  CAN_FEC_AUTO  CAN_QAM_256  CAN_QAM_AUTO  ...
DVB API Version 5.12, Current v5 delivery system: DVBT2
Supported delivery systems:
     DVBT
    [DVBT2]
     DVBC/ANNEX_A
Frequency range for the current standard:
From:            42.0 MHz
To:              1.00 GHz
```

Some kernels may number the frontends the other way round. Check with `dvb-fe-tool` first.

## Signal reporting quirks

- The **"Signal = xx dBm"** value from `cxd2841er` is meaningless. It was flat at ~22 with no signal, and jumped to 150 dBm with the antenna unplugged.
- Use the **status byte** instead:

| Bit | Value | Meaning |
|-----|-------|---------|
| HAS_SIGNAL | 0x01 | Some RF energy |
| HAS_CARRIER | 0x02 | DVB carrier found |
| HAS_VITERBI | 0x04 | FEC is stable |
| HAS_SYNC | 0x08 | Sync found |
| HAS_LOCK | 0x10 | **Locked, data flows** |

`0x00` is nothing at all. `0x0f` (Sync) means the signal is there but too noisy to lock. `0x1f` (Lock) is what you need.

## Real-world results

| Setup | Result |
|-------|--------|
| Small bundled whip, indoors, UHF full scan | `0x00` on every channel, nothing found |
| 0.5 m room antenna, Pi 5, MUX-3 482 MHz T2 | `0x0f` Sync, never Lock |
| Raspberry Pi 4 + proper antenna cable (house antenna) | **Lock `0x1f`** straight away |

Polish DVB-T2 uses 256-QAM, which needs a clean signal of roughly 20 dB C/N or more. Tips:

- Use the house antenna on coax. If it has an amplifier, the stick cannot power it.
- A short USB 2 extension away from the Pi and its USB 3 ports is a common tip. Here it made no difference to packet loss.
- Indoors, hold the antenna vertical, at a window facing the transmitter.

## Known issues

- **Kernel bug 217808:** some users see a short picture glitch (PES errors) every few seconds on this stick. Unresolved upstream. <https://bugzilla.kernel.org/show_bug.cgi?id=217808>
- **Packet loss from statistics reads.** Reading SNR, signal and error counters while the stick streams loses a TS packet on about 1 in 40 reads. Reading only the lock status is harmless. TVHeadend reads the full statistics every second by default, and at least every 8 s whatever its *Status period*; turn on *Force old status* ([page 6](06-tvheadend.md#which-reads-lose-packets-tested-without-tvheadend)). It may be the same thing as bug 217808, but that is not proven.
- **`rtl-sdr` blacklist:** if you have installed the `rtl-sdr` package, a file in `/etc/modprobe.d/` may blacklist `dvb_usb_rtl28xxu`, and `/dev/dvb` will not appear.
- **Raspberry Pi OS** kernels have no `dynamic_debug`, so `cxd2841er` debug messages cannot be enabled without building your own kernel.
- **Tuner can get stuck.** After long use the Sony frontend may stop locking on muxes it locked before (`Sync (0x0f)` only). Reload the driver or replug the stick: [page 4, troubleshooting](04-frequency-scanning.md#no-picture-check-the-lock-first).
- **TV and SDR exclusive.** Radio (SDR) mode needs the DVB driver unloaded; see [page 9](09-fm-dab-radio.md).

## Sources

- Astrometa 2018 patch: <https://patchwork.linuxtv.org/patch/52778>
- LinuxTV wiki: <https://linuxtv.org/wiki/index.php/Astrometa_DVB-T2>
- KOM1060 on Linux (SAT Kurier forum): <https://forum.satkurier.pl/topic/68131-tuner-dvb-t2-usb-do-linux/>
- KOM1060 RTL2832 report (elektroda.pl): <https://www.elektroda.pl/rtvforum/topic4117577.html>
