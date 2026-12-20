#!/usr/bin/env bash
# Record 30 s of one channel from channels.conf (current folder), print the codecs, then play the clip.
# Usage: ./play.sh "Channel name" [adapter] [frontend]
set -u
CH=${1:?channel name}; A=${2:-0}; F=${3:-1}

dvbv5-zap -a "$A" -f "$F" -c channels.conf "$CH" -P -t 30 -o test.ts

ffprobe -hide_banner -v error -show_entries stream=codec_name,width,height -of compact test.ts

ffplay -hide_banner test.ts
