#!/bin/sh
# Build the Pi's HEVC decoder driver (rpi-hevc-dec) with
# rpi-hevc-dec-keep-failed-refs.patch, so one damaged frame no longer
# breaks every frame after it until the next IDR frame (page 6).
#
#   scripts/rpi-hevc-dec-fix.sh build      # download the source, patch, build
#   scripts/rpi-hevc-dec-fix.sh load       # build, then swap it in until reboot
#   scripts/rpi-hevc-dec-fix.sh install    # build, then use it after every boot
#   scripts/rpi-hevc-dec-fix.sh uninstall  # back to the stock driver
#
# Needs linux-headers-rpi-v8 (installed on Pi OS) and network access to
# github.com. The source is taken at the exact commit of the running kernel,
# read from its Debian changelog. Stop Kodi and mpv before load/uninstall.
# After a kernel upgrade, run install again.
set -eu

ACTION=${1:-build}
KVER=$(uname -r)
HERE=$(cd "$(dirname "$0")" && pwd)
PATCH="$HERE/rpi-hevc-dec-keep-failed-refs.patch"
BUILD=${BUILD_DIR:-$HOME/.cache/rpi-hevc-dec-fix/$KVER}
DEST=/lib/modules/$KVER/updates/rpi-hevc-dec.ko
SRC=drivers/media/platform/raspberrypi/hevc_dec
FILES="hevc_d.c hevc_d.h hevc_d_h265.c hevc_d_h265.h hevc_d_hw.c hevc_d_hw.h hevc_d_video.c hevc_d_video.h"

build() {
    commit=$(zcat "/usr/share/doc/linux-image-$KVER/changelog.Debian.gz" |
             sed -n 's/.*Linux commit: *\([0-9a-f]\{40\}\).*/\1/p' | head -1)
    [ -n "$commit" ] || { echo "no Linux commit in the changelog of $KVER" >&2; exit 1; }
    echo "kernel $KVER, source commit $commit"
    rm -rf "$BUILD"; mkdir -p "$BUILD"
    for f in $FILES; do
        curl -sfL -o "$BUILD/$f" \
            "https://raw.githubusercontent.com/raspberrypi/linux/$commit/$SRC/$f"
    done
    patch -d "$BUILD" -p6 < "$PATCH"
    printf 'obj-m += rpi-hevc-dec.o\nrpi-hevc-dec-y = hevc_d.o hevc_d_video.o hevc_d_hw.o hevc_d_h265.o\n' \
        > "$BUILD/Kbuild"
    make -s -C "/lib/modules/$KVER/build" M="$BUILD" modules
    echo "built $BUILD/rpi-hevc-dec.ko"
}

swap_in() {   # $1: insmod <file> | modprobe
    sudo rmmod rpi_hevc_dec 2>/dev/null || true
    if [ "$1" = modprobe ]; then sudo modprobe rpi_hevc_dec; else sudo insmod "$2"; fi
    echo "loaded: $(cat /sys/module/rpi_hevc_dec/srcversion)"
}

case $ACTION in
    build) build ;;
    load) build; swap_in insmod "$BUILD/rpi-hevc-dec.ko" ;;
    install)
        build
        sudo install -D -m 644 "$BUILD/rpi-hevc-dec.ko" "$DEST"
        sudo depmod "$KVER"
        swap_in modprobe ;;
    uninstall)
        sudo rm -f "$DEST"
        sudo depmod "$KVER"
        swap_in modprobe ;;
    *) echo "usage: $0 build|load|install|uninstall" >&2; exit 2 ;;
esac
