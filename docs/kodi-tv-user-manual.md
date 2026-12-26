# Kodi TV: user manual (one page)

For the Pi 4 setup: Kodi on the desktop, live TV from TVHeadend on this Pi, Samsung TV on HDMI-0 (TV input 4). Setup details are in [page 7](07-kodi-deployment.md).

## Start watching

1. Turn the TV on with its remote. If it shows the Pi's input (**HDMI 4**), the last channel starts by itself; otherwise switch to HDMI 4. See [Turn the TV off and on](#turn-the-tv-off-and-on).
2. To change channel: **TV → Channels**, pick one, press **OK**. The picture appears in about a second.
3. If Kodi isn't running (for example after you closed it), the watcher starts it when the TV comes on. By hand: desktop menu *Sound & Video → Kodi*, or `kodi --audio-backend=pulseaudio` in a terminal. The sound needs that option, and the menu entry has it.

## Buttons

| What | TV remote (over CEC) | Keyboard |
|---|---|---|
| Move, select | arrows, **OK** | arrows, Enter |
| Back | **Return** | Backspace / Esc |
| Next / previous channel | **CH ∧ / CH ∨**, or **∧ / ∨** then **OK**, or number keys | PgUp / PgDn, or ↑ / ↓ then Enter, or number keys |
| Channel info, programme guide | **Info**, **Guide** | `i`, `e` |
| On-screen menu / channel list while watching | **OK** | Enter / hold Enter |
| Pause (time-shift) / stop | **Pause** / **Stop** | Space / `x` |
| Volume | **TV remote, as usual** (leave Kodi at 100 %) | – |
| Fullscreen ↔ window (TV keeps playing, desktop reachable) | **Blue** | `\` (backslash), or middle mouse button |

The remote row is what libcec maps. Navigating Kodi with the Samsung remote works; the other keys are not all checked yet, and Samsung TVs don't always pass CH ∧/∨ to other devices.

## Turn the TV off and on

Kodi starts at login and waits, idle. The **kodi-cec-watcher** service makes it follow the TV, so the TV remote's power button is all you need:

- **On:** the TV returns to the last input. If that is the Pi (HDMI 4), the last channel starts by itself within a few seconds. If you switch to HDMI 4 later, for example from the TV's Netflix app, the channel starts then.
- **Off, or switched to another input:** playback stops and the tuner is free. The channel is remembered.
- **After a power cut:** the Pi boots, Kodi starts idle, and the TV stays off. Neither Kodi nor the watcher ever turns the TV on or switches its input.
- If Kodi is not running when the TV comes on, the watcher starts it first (about 15 s).
- **Don't use Kodi's *Power → Power off system*:** it shuts the Pi down. *Power → Exit* only closes Kodi; the watcher starts it again the next time the TV comes on.

Kodi's CEC settings for this (*Settings → System → Input → Peripherals → CEC Adapter*, settings level *Advanced*): *Switch source to this device on startup* off, *Devices to power on during startup* None, *Devices to power off during shutdown* None, *When the TV is switched off* Stop playback, *Action when switching to another source* None (the watcher stops playback; this Samsung announces itself as the source about 9 s after power-on while still showing HDMI 4, and Kodi would stop on that). *Allow remote to control Kodi* stays on.

Check the watcher: `journalctl -u kodi-cec-watcher@$USER -f` shows the TV's power and input as it sees them.

## If something goes wrong

| What you see | What to do |
|---|---|
| Black picture, or "no signal" in Kodi | Check the tuner lock: [page 4, "No picture: check the lock first"](04-frequency-scanning.md). |
| Kodi freezes when you stop or change channel | `pkill -KILL kodi.bin`, then check `grep CmaFree /proc/meminfo`. Below 100 MB means video memory is full, usually from a connected VNC viewer: disconnect it, or run `sudo systemctl restart wayvnc`. |
| No sound | Kodi was started without `--audio-backend=pulseaudio`. Close it and start it from the menu. |
| Remote does nothing | On the TV: *Settings → General → External Device Manager → Anynet+ (HDMI-CEC)* must be on. In Kodi: the CEC Adapter settings above. |
| TV on, but the channel doesn't start | `journalctl -u kodi-cec-watcher@$USER -n 30`: it needs `power: on` and `active_pa: 4.0.0.0`. After the watcher restarts, it learns the input only when the TV announces it: switch the TV to another input and back to HDMI 4. |
| Video loops a moment while the sound plays on | TVHeadend's tuner polling must be off ([page 6](06-tvheadend.md#stop-the-tuners-statistics-polling)). If it never ends until you change channel, the patched decoder driver isn't loaded, for example after a reboot or a kernel upgrade ([page 6](06-tvheadend.md#fix-the-decoder-driver-rpi-hevc-dec)). |
