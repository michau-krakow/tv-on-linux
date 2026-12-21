# Kodi TV: user manual (one page)

For the Pi 4 setup: Kodi on the desktop, live TV from TVHeadend on this Pi, Samsung TV on HDMI-0 (TV input 4). Setup details are in [page 7](07-kodi-deployment.md).

## Start watching

1. Turn the TV on with its remote and pick the Pi's input (**HDMI 4**). When Kodi starts it asks the TV over HDMI-CEC to switch to it, so this step is often automatic.
2. Start **Kodi** from the desktop menu (*Sound & Video → Kodi*). The menu entry starts it with `--audio-backend=pulseaudio`, which the sound needs. From a terminal: `kodi --audio-backend=pulseaudio`.
3. Open **TV → Channels**, pick a channel, press **OK**. The picture appears in about a second.
4. Press `\` (keyboard) to switch between full screen and a window.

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

The remote row is what libcec maps. The TV answers CEC, but the key forwarding is **not tested yet**; Samsung TVs don't always pass CH ∧/∨ to other devices.

## Turn the TV off and on

- **Off:** press power on the TV remote. The Pi stays on. Over CEC the TV tells Kodi it went to standby, and Kodi does what *When the TV is switched off* says. The default, *Suspend*, does nothing on a Pi, so the channel keeps playing and the tuner stays busy. Change it once (below) to *Stop playback*.
- **On:** press power on the TV remote. The TV returns to the last input, so you see Kodi. Pick a channel again. Starting the last channel by itself comes in a later step.
- **Don't use Kodi's *Power → Power off system*:** it shuts the Pi down, and because *Put devices in standby when the computer goes to standby* is on, the TV turns off with it. *Power → Exit* only closes Kodi.

## One-time setting: stop TV when the TV is switched off

*Settings (gear) → System → Input → Peripherals → CEC Adapter → When the TV is switched off → **Stop playback***. If *Peripherals* is not shown, switch the settings level at the bottom left of the menu to *Advanced*. On the same page, *Allow remote to control Kodi* (*Enabled*) must be on.

## If something goes wrong

| What you see | What to do |
|---|---|
| Black picture, or "no signal" in Kodi | Check the tuner lock: [page 4, "No picture: check the lock first"](04-frequency-scanning.md). |
| Kodi freezes when you stop or change channel | `pkill -KILL kodi.bin`, then check `grep CmaFree /proc/meminfo`. Below 100 MB means video memory is full, usually from a connected VNC viewer: disconnect it, or run `sudo systemctl restart wayvnc`. |
| No sound | Kodi was started without `--audio-backend=pulseaudio`. Close it and start it from the menu. |
| Remote does nothing | On the TV: *Settings → General → External Device Manager → Anynet+ (HDMI-CEC)* must be on. In Kodi: the CEC Adapter setting above. |
