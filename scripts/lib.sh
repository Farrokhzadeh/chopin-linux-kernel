#!/usr/bin/env bash

set -Eeuo pipefail

PROJECT_ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
# shellcheck source=../SOURCE.lock
source "$PROJECT_ROOT/SOURCE.lock"

WORK_ROOT="${WORK_ROOT:-$PROJECT_ROOT/.work}"
KERNEL_DIR="${KERNEL_DIR:-$WORK_ROOT/kernel}"
TOOLCHAIN_DIR="${TOOLCHAIN_DIR:-$WORK_ROOT/proton-clang-13}"
OUT_DIR="${OUT_DIR:-$WORK_ROOT/out}"
DIST_DIR="${DIST_DIR:-$PROJECT_ROOT/dist}"
JOBS="${JOBS:-$(nproc)}"

export ARCH=arm64
export LC_ALL=C

die() {
    printf 'error: %s\n' "$*" >&2
    exit 1
}

require_command() {
    command -v "$1" >/dev/null 2>&1 || die "required command not found: $1"
}


# Dedicated build switches. Never append arbitrary input to the kernel command line.
chopin_power_policy() {
    chopin_cmdline='systemd.unified_cgroup_hierarchy=0 loglevel=4 transparent_hugepage=madvise'
    chopin_off=()
    local device value
    case "${CHOPIN_PROFILE:-headless}" in
        compatibility) return 0 ;;
        headless) ;;
        *) die "unknown CHOPIN_PROFILE" ;;
    esac
    for device in MALI APU ADSP VRF12 BT; do
        value="CHOPIN_DISABLE_$device"
        case "${!value:-auto}" in
            0) continue ;;
            1) ;;
            # VRF12 (1.2V RF LDO, 0 DT users) is cut by default on the
            # headless server. Wi-Fi runs off vcn13/vcn18; whether the
            # connectivity firmware tolerates losing VRF12 is verified on
            # device after each flash. Set CHOPIN_DISABLE_VRF12=0 to keep
            # the rail lit if Wi-Fi fails to associate.
            auto) case "$device" in VRF12) ;; *) continue ;; esac ;;
            *) die "$value must be 0, 1 or auto" ;;
        esac
        case "$device" in
            VRF12) chopin_cmdline+=' chopin.vrf12_off=1' ;;
            BT) chopin_cmdline+=' chopin.btif_off=1 module_blacklist=bt_drv_6893' ;;
            *) chopin_off+=("CHOPIN_DISABLE_$device") ;;
        esac
    done
}
