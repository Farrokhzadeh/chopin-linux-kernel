#!/usr/bin/env bash
# Transform a *copy* of the full Chopin vendor DTB for a headless build.
# Do not pass the small community overlay, a DTBO, or an entire boot image.
set -Eeuo pipefail
source "$(dirname "$0")/lib.sh"

[[ $# == 2 ]] || die "usage: $0 full-vendor.dtb headless.dtb"
require_command fdtget
require_command fdtput
source_dtb="$1"
dest="$2"
[[ -f "$source_dtb" ]] || die "input DTB missing"
[[ ! -e "$dest" ]] || die "output already exists; preserve original"
# Require characteristic nodes from the full Xiaomi device tree.
for node in /pinctrl /dsi@1400e000 /touch /fingerprint; do
    fdtget -p "$source_dtb" "$node" >/dev/null ||
        die "missing $node; expected full Chopin vendor DTB"
done
tmp="$(mktemp -- "${dest}.XXXXXX")"
trap 'rm -f -- "$tmp"' EXIT
cp -- "$source_dtb" "$tmp"

disable() {
    fdtput -t s "$tmp" "$1" status disabled
    printf 'Disabled %s\n' "$1"
}

# Walk child names, not raw compiled strings. Do not disable controller
# buses, PMIC providers, clocks, reserved memory, modem shutdown or Wi-Fi.
walk() {
    local parent="$1" children child node
    children="$(fdtget -l "$tmp" "$parent")"
    while IFS= read -r child; do
        [[ -n "$child" ]] || continue
        node="${parent%/}/$child"
        case "$node" in
            /touch|/xiaomi_touch|/fingerprint|/spi1@11010000/fingerprint@0|\
            /dsi@1400e000|/dsi@1410e000|/disp_leds|/dsi_te|\
            /i2c6@11F01000/i2c_lcd_bias@11|/i2c9@11CB1000/i2c_lcd_dvdd@50|\
            /kd_camera_hw1@1a004000|/camera_af_hw_node|\
            /i2c*/camera_*|/md1_sim1_hot_plug_eint|/md1_sim2_hot_plug_eint|\
            /i2c7@11D03000/st21nfc@08|/i2c7@11D03000/nfc@08|/nfc|/irq_nfc)
                disable "$node"
                ;;
            *)
                walk "$node"
                ;;
        esac
    done <<< "$children"
}

walk /
mv -- "$tmp" "$dest"
trap - EXIT
printf 'Headless full DTB: %s\n' "$dest"
