# 3. Intro to dvb-tools (libdvbv5 utilities)

[← Back to README](../README.md)

`dvb-tools` is the command-line toolkit that ships with **v4l-utils** and uses the Linux DVB API v5 (`libdvbv5`). It is the quickest way to prove a tuner works before you add TVHeadend or Kodi.

## Installation

| Distro | Command | Notes |
|--------|---------|-------|
| Debian, Ubuntu, Raspberry Pi OS | `sudo apt install dvb-tools` | Pulls in `libdvbv5-0` |
| Fedora | `sudo dnf install v4l-utils` | Tools are part of v4l-utils |
| Arch | `sudo pacman -S v4l-utils` | Same |
| LibreELEC | Not available | Use TVHeadend's own scanner |

Useful extras:

```bash
sudo apt install ffmpeg mpv vlc        # ffprobe/ffplay, players
sudo apt install dtv-scan-tables       # predefined mux lists in /usr/share/dvb/dvb-t/
sudo apt install w-scan                # blind scanner (w_scan2 is the maintained fork, may need building)
```

`dtv-scan-tables` can be stale. The Debian/Ubuntu package is a 2019 snapshot, so the Polish files (`pl-Warszawa`, …) predate the 2020–2022 move to DVB-T2. Build your own scan file instead ([page 4](04-frequency-scanning.md)).

The DVB device nodes need group `video`. Add yourself if commands fail with "permission denied":

```bash
sudo usermod -aG video $USER     # then log out and back in
```

## The tools

| Tool | What it is for |
|------|----------------|
| `dvb-fe-tool` | Show and set a frontend: name, capabilities, delivery systems, frequency range. Live stats with `-m` |
| `dvbv5-scan` | Tune each entry of a scan file, read PAT/SDT/NIT, and write a channel list |
| `dvbv5-zap` | Tune one channel (or frequency) from a channel list, monitor lock and quality, record or pipe the stream |
| `dvb-format-convert` | Convert channel lists between DVBV5, ZAP, CHANNEL and VDR formats |
| `dvbv5-daemon` | Exposes a tuner over TCP so that `dvbv5-zap`/`dvb-fe-tool -H host` can use it remotely |

Every tool takes `-a ADAPTER -f FRONTEND`. On the KOM1060 / Astrometa that is always `-a 0 -f 1`.

### dvb-fe-tool

```bash
dvb-fe-tool -a 0 -f 1                 # name, capabilities, delivery systems, frequency range
dvb-fe-tool -a 0 -f 1 -d DVBT2        # set the default delivery system
dvb-fe-tool -a 0 -f 1 -m              # live stats while another program has the channel tuned
dvb-fe-tool -D                        # watch devices being plugged in and out
```

### dvbv5-scan

```
dvbv5-scan [options] <scan file>
```

| Option | Meaning |
|--------|---------|
| `-a 0 -f 1` | Adapter and frontend |
| `-o channels.conf` | Output file (default `dvb_channel.conf`) |
| `-O ZAP\|VDR\|CHANNEL\|DVBV5` | Output format (default DVBV5) |
| `-T 2` | Multiply timeouts. Helps with weak or slow-locking signals |
| `-C PL` | Country code for defaults |
| `-v` | Verbose, prints tuning parameters and status lines |
| `-G` | Write the parameters the frontend actually locked with |
| `-N` | Take parameters from the NIT table |
| `-F` | Scan only the file's frequencies, ignore others announced in the NIT |

The scan file (DVBV5 format), one block per frequency:

```ini
[CH22]
	DELIVERY_SYSTEM = DVBT2
	FREQUENCY = 482000000
	BANDWIDTH_HZ = 8000000
	STREAM_ID = 0
```

For DVB-T2 you do not need to give modulation, FEC or guard interval, because they are read from the signal (L1 signalling). `STREAM_ID` is the PLP; national TV uses PLP 0.

Two gotchas:

1. **No lock means no output file.** `channels.conf` is only written when at least one service is found.
2. **Repeated frequencies are skipped.** If the same frequency appears twice in one file (for example once as DVBT2 and once as DVBT), the second entry is dropped. Use one file per delivery system.

### dvbv5-zap

```
dvbv5-zap [options] <channel name>      # or a frequency/section name with -m
```

| Option | Meaning |
|--------|---------|
| `-c channels.conf` | Channel list from `dvbv5-scan` |
| `-m` | Monitor mode: print lock status, signal, C/N, BER, UCB continuously |
| `-r` | Set up `/dev/dvb/adapter0/dvr0` so another program can read the stream |
| `-p` | Add PAT/PMT to the stream (implies `-r`). Players need this |
| `-P` | Pass all PIDs (the whole multiplex) |
| `-o file` | Record to a file. `-o -` writes to stdout |
| `-t 30` | Stop after 30 s |
| `-x` | Tune and exit |

Examples:

```bash
# Signal check on a scan-file entry (section name "T")
dvbv5-zap -a 0 -f 1 -c one.conf -m T

# Record 30 s of one channel and inspect it
dvbv5-zap -a 0 -f 1 -c channels.conf "TVP1 HD" -p -t 30 -o test.ts
ffprobe -hide_banner -v error -show_entries stream=codec_name,width,height -of compact test.ts
#  expected for Polish DVB-T2:  codec_name=hevc|width=1920|height=1080

# Watch live: tune in one terminal, play in another
dvbv5-zap -a 0 -f 1 -c channels.conf "TVP1 HD" -p
mpv /dev/dvb/adapter0/dvr0

# Or in one line through stdout
dvbv5-zap -a 0 -f 1 -c channels.conf "TVP1 HD" -p -o - | mpv -
```

### dvb-format-convert

```bash
# DVBV5 → ZAP (for mpv/mplayer "dvb://" or older tools). ZAP needs -s.
dvb-format-convert -I DVBV5 -O ZAP -s DVBT2 channels.conf channels.zap

# DVBV5 → VDR
dvb-format-convert -I DVBV5 -O VDR channels.conf channels.vdr
```

## Reading the output

### Status byte

| Output | Status | Meaning | What to do |
|--------|--------|---------|------------|
| `(0x00)` | nothing | No RF that the demod recognises | Antenna, cable, wrong frontend, wrong frequency |
| `Sync (0x0f)` | signal + carrier + viterbi + sync | Signal is there, too noisy to decode | Better antenna or placement, try another mux |
| `Lock (0x1f)` | all of the above + lock | Data flows | Scan will find services |

### Quality values

| Field | Meaning | Good |
|-------|---------|------|
| `C/N` (SNR) | Carrier-to-noise in dB | For 256-QAM T2: about 20 dB or more |
| `postBER` / `preBER` | Bit error rate | As close to 0 as possible |
| `UCB` | Uncorrected blocks | Should stop increasing |
| `Signal` | Strength | Driver-specific. On `cxd2841er` it means nothing; ignore it |

## Listing what a scan found

```bash
grep -c '^\[' channels.conf                                   # number of services
awk '/^\[/{n=$0} /FREQUENCY/{print $3/1e6" MHz "n}' channels.conf | sort -n
```

## Sources

- v4l-utils / libdvbv5: <https://git.linuxtv.org/v4l-utils.git>
- `dvbv5-scan --help`, `dvbv5-zap --help` (v4l-utils 1.26)
