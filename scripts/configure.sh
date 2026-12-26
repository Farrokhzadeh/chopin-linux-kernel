#!/usr/bin/env bash

set -Eeuo pipefail
source "$(dirname "$0")/lib.sh"

chopin_power_policy
"$PROJECT_ROOT/scripts/prepare-source.sh"
mkdir -p "$OUT_DIR"

make -C "$KERNEL_DIR" O="$OUT_DIR" ARCH=arm64 "$KERNEL_DEFCONFIG"

"$KERNEL_DIR/scripts/config" --file "$OUT_DIR/.config" \
    --enable SYSVIPC \
    --enable IPC_NS \
    --enable POSIX_MQUEUE \
    --enable CGROUP_DEVICE \
    --enable BRIDGE_NETFILTER \
    --enable NETFILTER_XT_MATCH_ADDRTYPE \
    --enable IP6_NF_NAT \
    --enable IP6_NF_TARGET_MASQUERADE \
    --enable IP_VS \
    --enable IP_VS_NFCT \
    --enable IP_VS_PROTO_TCP \
    --enable IP_VS_PROTO_UDP \
    --enable IP_VS_RR \
    --enable NETFILTER_XT_MATCH_IPVS \
    --enable CGROUP_PIDS \
    --enable CFS_BANDWIDTH \
    --enable BLK_CGROUP \
    --enable BLK_DEV_THROTTLING \
    --enable CGROUP_PERF \
    --enable FUSE_FS \
    --set-str CMDLINE "$chopin_cmdline" \
    --disable CMDLINE_FROM_BOOTLOADER \
    --enable CMDLINE_EXTEND \
    --disable CMDLINE_FORCE \
    --set-str LOCALVERSION "-g$KERNEL_COMMIT" \
    --disable LOCALVERSION_AUTO

case "${CHOPIN_PROFILE:-headless}" in
    headless)
        for symbol in "${chopin_off[@]}"; do
            "$KERNEL_DIR/scripts/config" --file "$OUT_DIR/.config" --enable "$symbol"
        done
        # HZ is a choice symbol; the vendor defconfig selects HZ_250, so
        # drop that option first or olddefconfig reverts CONFIG_HZ_100.
        "$KERNEL_DIR/scripts/config" --file "$OUT_DIR/.config" \
            --disable HZ_250 \
            --enable HZ_100
        # Apply explicit symbols to the vendor defconfig before resolving dependencies.
        while IFS= read -r entry; do
            case "$entry" in
                CONFIG_*=y)
                    symbol="${entry#CONFIG_}"
                    "$KERNEL_DIR/scripts/config" --file "$OUT_DIR/.config" --keep-case --enable "${symbol%=y}"
                    ;;
                '# CONFIG_'*' is not set')
                    symbol="${entry#\# CONFIG_}"
                    "$KERNEL_DIR/scripts/config" --file "$OUT_DIR/.config" --keep-case --disable "${symbol% is not set}"
                    ;;
            esac
        done < "$PROJECT_ROOT/config/headless.config"
        ;;
    compatibility)
        "$KERNEL_DIR/scripts/config" --file "$OUT_DIR/.config" --disable CHOPIN_HEADLESS
        ;;
    *) die "CHOPIN_PROFILE must be headless or compatibility" ;;
esac

make -C "$KERNEL_DIR" O="$OUT_DIR" ARCH=arm64 olddefconfig
"$PROJECT_ROOT/scripts/verify-config.sh" "$OUT_DIR/.config"

