#!/usr/bin/env bash
set -Eeuo pipefail
source "$(dirname "$0")/../scripts/lib.sh"
unset CHOPIN_DISABLE_{MALI,APU,ADSP,VRF12,BT}
CHOPIN_PROFILE=headless
base='systemd.unified_cgroup_hierarchy=0 loglevel=4'
chopin_power_policy
[[ "$chopin_cmdline" == "$base" ]]
[[ "${chopin_off[*]}" == 'CHOPIN_DISABLE_MALI CHOPIN_DISABLE_APU CHOPIN_DISABLE_ADSP' ]]
CHOPIN_DISABLE_MALI=0 CHOPIN_DISABLE_ADSP=0 chopin_power_policy
[[ "${chopin_off[*]}" == CHOPIN_DISABLE_APU ]]
CHOPIN_DISABLE_APU=0 chopin_power_policy
[[ "${chopin_off[*]}" == 'CHOPIN_DISABLE_MALI CHOPIN_DISABLE_ADSP' ]]
CHOPIN_DISABLE_BT=1 chopin_power_policy
[[ "$chopin_cmdline" == "$base chopin.btif_off=1 module_blacklist=bt_drv_6893" ]]
CHOPIN_DISABLE_VRF12=1 chopin_power_policy
[[ "$chopin_cmdline" == "$base chopin.vrf12_off=1" ]]
CHOPIN_PROFILE=compatibility CHOPIN_DISABLE_BT=1 CHOPIN_DISABLE_VRF12=1 chopin_power_policy
[[ "$chopin_cmdline" == "$base" && ${#chopin_off[@]} == 0 ]]
if (CHOPIN_DISABLE_BT=invalid chopin_power_policy) 2>/dev/null; then exit 1; fi
echo 'Headless build switch checks passed'
