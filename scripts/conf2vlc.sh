#!/usr/bin/env bash
# Convert a libdvbv5 channels.conf (DVBV5 format, from dvbv5-scan) into a VLC
# playlist, one entry per service. VLC then tunes the card itself, so you open
# ONE app instead of the dvbv5-zap + mpv pair.
#
# Usage:
#   ./conf2vlc.sh channels.conf           > channels.m3u    # extended M3U (default)
#   ./conf2vlc.sh -x channels.conf        > channels.xspf   # XSPF
#   vlc channels.m3u          # pick a channel from the playlist; n/p = next/prev
#
# Each entry is a dvb-t2:// (or dvb-t://) MRL with the mux frequency, the
# bandwidth, and program=<SERVICE_ID> so VLC selects the right service on the mux.
# Non-zero DVB-T2 PLPs are rare here (national TV is PLP 0); if a mux needs one,
# add  #EXTVLCOPT:dvb-stream-id=N  (M3U) to that entry by hand.
set -u

fmt=m3u
if [ "${1:-}" = "-x" ]; then fmt=xspf; shift; fi
conf=${1:?usage: conf2vlc.sh [-x] channels.conf}
[ -r "$conf" ] || { echo "cannot read $conf" >&2; exit 1; }

awk -v fmt="$fmt" '
function xml(s) { gsub(/&/,"\\&amp;",s); gsub(/</,"\\&lt;",s); gsub(/>/,"\\&gt;",s); return s }
function flush(   scheme, bw) {
  if (name == "") return
  if      (delsys ~ /DVBT2/) scheme="dvb-t2"
  else if (delsys ~ /DVBC/)  scheme="dvb-c"
  else if (delsys ~ /DVBS2/) scheme="dvb-s2"
  else if (delsys ~ /DVBS/)  scheme="dvb-s"
  else                       scheme="dvb-t"
  bw = (bwhz != "") ? int(bwhz/1000000) : ""
  n++
  e[n,"name"] = name
  e[n,"mrl"]  = scheme "://frequency=" freq
  e[n,"bw"]   = bw
  e[n,"sid"]  = sid
  name=freq=delsys=bwhz=sid=""
}
/^\[/ { flush(); name=$0; sub(/^\[/,"",name); sub(/\]$/,"",name); next }
$1=="FREQUENCY"       { freq=$3;   next }
$1=="DELIVERY_SYSTEM" { delsys=$3; next }
$1=="BANDWIDTH_HZ"    { bwhz=$3;   next }
$1=="SERVICE_ID"      { sid=$3;    next }
END {
  flush()
  if (n == 0) { print "no services found in input" > "/dev/stderr"; exit 1 }
  if (fmt == "m3u") {
    print "#EXTM3U"
    for (i=1;i<=n;i++) {
      printf "#EXTINF:-1,%s\n", e[i,"name"]
      if (e[i,"bw"]  != "") print "#EXTVLCOPT:dvb-bandwidth=" e[i,"bw"]
      if (e[i,"sid"] != "") print "#EXTVLCOPT:program="       e[i,"sid"]
      print e[i,"mrl"]
    }
  } else {
    print "<?xml version=\"1.0\" encoding=\"UTF-8\"?>"
    print "<playlist xmlns=\"http://xspf.org/ns/0/\" xmlns:vlc=\"http://www.videolan.org/vlc/playlist/ns/0/\" version=\"1\">"
    print "  <trackList>"
    for (i=1;i<=n;i++) {
      print  "    <track>"
      printf "      <location>%s</location>\n", e[i,"mrl"]
      printf "      <title>%s</title>\n", xml(e[i,"name"])
      print  "      <extension application=\"http://www.videolan.org/vlc/playlist/0\">"
      if (e[i,"bw"]  != "") printf "        <vlc:option>dvb-bandwidth=%s</vlc:option>\n", e[i,"bw"]
      if (e[i,"sid"] != "") printf "        <vlc:option>program=%s</vlc:option>\n", e[i,"sid"]
      print  "      </extension>"
      print  "    </track>"
    }
    print "  </trackList>"
    print "</playlist>"
  }
  printf "%d services written\n", n > "/dev/stderr"
}
' "$conf"
