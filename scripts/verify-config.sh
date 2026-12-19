#!/usr/bin/env bash

set -Eeuo pipefail
source "$(dirname "$0")/lib.sh"

config="${1:-}"
[[ -f "$config" ]] || {
    printf 'usage: %s path/to/.config\n' "$0" >&2
    exit 2
}

required_y=(
    SYSVIPC IPC_NS POSIX_MQUEUE CGROUP_DEVICE BRIDGE_NETFILTER
    NETFILTER_XT_MATCH_ADDRTYPE IP6_NF_NAT IP6_NF_TARGET_MASQUERADE
    IP_VS IP_VS_NFCT IP_VS_PROTO_TCP IP_VS_PROTO_UDP IP_VS_RR
    NETFILTER_XT_MATCH_IPVS CGROUP_PIDS CFS_BANDWIDTH BLK_CGROUP
    BLK_DEV_THROTTLING CGROUP_PERF FUSE_FS OVERLAY_FS F2FS_FS BLK_DEV_DM
    DM_CRYPT DM_VERITY
)

chopin_power_policy
if [[ "${CHOPIN_PROFILE:-headless}" == headless ]]; then
    required_y+=(CHOPIN_HEADLESS "${chopin_off[@]}")
fi
failed=0
for symbol in "${required_y[@]}"; do
    if ! grep -qx "CONFIG_${symbol}=y" "$config"; then
        printf 'missing: CONFIG_%s=y\n' "$symbol" >&2
        failed=1
    fi
done

grep -Fqx "CONFIG_CMDLINE=\"$chopin_cmdline\"" "$config" || {
    printf 'wrong cgroup or radio boot policy\n' >&2
    failed=1
}
grep -qx 'CONFIG_CMDLINE_EXTEND=y' "$config" || {
    printf 'missing: CONFIG_CMDLINE_EXTEND=y\n' >&2
    failed=1
}

grep -Fqx "CONFIG_LOCALVERSION=\"-g$KERNEL_COMMIT\"" "$config" || {
    printf 'missing: pinned local version suffix\n' >&2
    failed=1
}
grep -qx '# CONFIG_LOCALVERSION_AUTO is not set' "$config" || {
    printf 'automatic local version must be disabled\n' >&2
    failed=1
}

(( failed == 0 )) || exit 1
printf 'Kernel configuration verification passed.\n'

