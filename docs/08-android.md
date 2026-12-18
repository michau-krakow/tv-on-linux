# 8. Android considerations

[← Back to README](../README.md)

## Short answer

There are two ways to get DVB-T2 on Android:

| Approach | How | Reliability |
|----------|-----|-------------|
| **A. Network client (recommended)** | Tuner stays on Linux with TVHeadend. Android runs Kodi (pvr.hts), VLC (M3U playlist) or an HTSP app over Wi-Fi | High. Nothing device-specific on the phone |
| **B. USB tuner directly on the phone** | Tuner on USB-C OTG, *DVB-T Driver* app + a viewer app such as DVBTTelevizor | Likely works with supported sticks, not guaranteed on every phone or Android version |

Treat B as a bonus for travel or a holiday house. Build A as the main setup.

## A. Android as a network client

| App | Connects with | Notes |
|-----|---------------|-------|
| Kodi for Android | pvr.hts → `<tvh-host>:9982` | Same channels, guide and recordings as the Pi |
| VLC for Android | `http://<tvh-host>:9981/playlist/channels` | Simplest. Create a TVHeadend user with streaming rights |
| HTSP clients (e.g. TVHClient) | HTSP | Remote-style guide app. Check the app is still maintained |
| Jellyfin app | Jellyfin server reading TVHeadend | Needs a server that can transcode if the phone or app cannot play HEVC |

Any Android TV / Google TV box on another HDMI input works the same way, and it also covers Netflix, Prime Video etc. with their official apps.

## B. USB tuner directly on Android

### Software

| Component | What it does | Source |
|-----------|--------------|--------|
| **DVB-T Driver** (AndroidDvbDriver, Martin Marinov / Signalware) | Userspace USB driver, no root. Exposes the tuner to apps | Play Store `info.martinmarinov.dvbdriver`, <https://github.com/signalwareltd/AndroidDvbDriver> |
| **DVBTTelevizor** | Scans, plays (LibVLC), basic EPG and recording | <https://github.com/petrj/DVBTTelevizor> |
| Other apps that use the DVB-T Driver | Various | See the driver's README |

What the source code showed when checked on 15 December 2026:

- AndroidDvbDriver v1.44 targets Android 16 (SDK 36).
- It whitelists **`15f4:0131` "Astrometa DVB-T2"**, probes the demod at register 0xfdd8 and selects **CXD2837ER** on chip ID 0xb1 (MN88472/MN88473 are handled too). CXD2837ER support arrived in v1.42 (April 2023).
- MyGica T230 (`0572:c688`) and T230C (`0572:c689`) are listed. T230C v2/Lite IDs (`c68a`, `c699`, `c69a`, `689a`) are **not**.
- Plain RTL2832U + R820T/R828D sticks work for DVB-T only. RTL-SDR Blog V4 is unsupported on purpose.
- DVBTTelevizor was actively developed in December 2026 (.NET MAUI, Android 6+). It still needs the DVB-T Driver app.

No public test on a OnePlus 12 or with a Rebel KOM1060 was found, so it is "likely to work", not proven.

### What kind of Android device

| Requirement | Why |
|-------------|-----|
| USB host / OTG support | Almost all current phones and many TV boxes |
| Enough OTG power (~250–350 mA estimated for an RTL2832 + CXD2837ER stick) | Phones usually supply 500 mA or more. Use a powered hub if the stick drops out |
| Hardware HEVC decoder | Polish DVB-T2 is HEVC. Any recent Snapdragon, Dimensity, Tensor or Exynos is fine |
| Android version supported by the driver | v1.44 targets Android 16 |
| USB-C hub with PD pass-through, HDMI and USB-A | To use the tuner **and** HDMI out (and charging) at the same time. HDMI-over-USB-C uses the only port otherwise |

Android TV boxes with a USB-A port can work too, if the box allows the driver app to access USB devices.

### How to approach it

1. Install **DVB-T Driver** from the Play Store, then **DVBTTelevizor**.
2. Plug the stick in (through a hub if you also want HDMI or charging). Accept the USB permission prompt for the driver app.
3. Connect a proper antenna. The phone is a noisy RF environment too, and the bundled whip is rarely enough for DVB-T2.
4. Scan in DVBTTelevizor (DVB-T2, 8 MHz, your local frequencies help).
5. Set both apps to **Unrestricted** battery use. OxygenOS and similar skins kill background services aggressively.
6. If it does not work, check the driver app's own diagnostic screen. Report the USB ID and chips.

### Risks

- Not every hardware batch with the same USB ID uses the same demodulator.
- OEM USB stacks and battery managers differ.
- HDMI + tuner + charging through one hub is untested on many phones.
- No EPG/recording comparable to TVHeadend + Kodi.

## Recommendation

Use the Linux + TVHeadend setup as the main TV backend and use Android as a client over the network. Try the direct USB path with the same stick when you need TV away from home.

## Sources

- AndroidDvbDriver: <https://github.com/signalwareltd/AndroidDvbDriver>
- DVB-T Driver on Play Store: <https://play.google.com/store/apps/details?id=info.martinmarinov.dvbdriver>
- DVBTTelevizor: <https://github.com/petrj/DVBTTelevizor>
