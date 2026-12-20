# Helper scripts

Small scripts used while testing the KOM1060 / Astrometa stick. Each docs page also shows the plain bash commands, so you don't need them.

| Script | What it does | Usage |
|--------|--------------|-------|
| [`kom1060-test.sh`](kom1060-test.sh) | Checks modules, dmesg and frontends, then scans UHF 21–48 | `./kom1060-test.sh [adapter] [frontend]` (default `0 1`) |
| [`mk-fullband.sh`](mk-fullband.sh) | Writes `full-t2.conf` and `full-t.conf`: VHF E2–E12 (7 MHz) + UHF 21–69 (8 MHz), 60 frequencies | `bash mk-fullband.sh` |
| [`scan-pl.sh`](scan-pl.sh) | Runs separate DVB-T2 and DVB-T passes for a list of MHz values and merges them into `channels.conf` | `./scan-pl.sh 482 538 554` (no args = UHF 21–48) |
| [`play.sh`](play.sh) | Records 30 s of a channel, prints the codecs with ffprobe, plays the clip with ffplay | `./play.sh "TVP1 HD" [adapter] [frontend]` |
| [`conf2vlc.sh`](conf2vlc.sh) | Converts a `channels.conf` into a VLC playlist (one self-tuning entry per service) so VLC plays TV on its own | `./conf2vlc.sh channels.conf > channels.m3u` (`-x` for XSPF) |

Requirements: `dvb-tools` (or `v4l-utils`) and `ffmpeg`. Output goes to `~/kom1060-test/` unless `OUT=` is set.

`kom1060-test.sh` puts T and T2 entries with the same frequency in one file, and `dvbv5-scan` skips the repeats. Use `scan-pl.sh` or `mk-fullband.sh` for complete results.
