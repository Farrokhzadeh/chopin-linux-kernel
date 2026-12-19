# Headless configuration

Use `CHOPIN_PROFILE=headless make` for a dedicated server without a display or
cellular service. The compatibility profile keeps the original driver selection.
Use separate output directories when retaining artifacts for both profiles.

The [configuration fragment](../config/headless.config) is applied to the pinned
Chopin defconfig before Kconfig resolves dependencies. The effective settings
appear in `dist/kernel.config`. The profile keeps the vendor kernel release,
scheduler statistics layout and shared connectivity interfaces. Collection of
scheduler statistics is off by default in the pinned scheduler.

## Accelerator and radio build switches

The headless profile skips Mali probe, prevents APUSYS userspace opens,
skips VPU and MDLA startup together and skips both ADSP cores. Driver
symbols remain linked. The APU power controller, middleware registration,
EDMA, GPU frequency controller and shared clock infrastructure remain
available to vendor kernel clients. These changes prevent Linux workloads
from starting the engines. Bootloader or firmware power votes may persist.

Each switch accepts 1 (disable), 0 (retain), or auto (the default below).
The compatibility profile ignores these switches. Use the same environment
for standalone configuration verification. Run `bash tests/headless-power.sh`
to check the switch combinations.

| Variable | Default | Behavior when set to 1 |
| --- | --- | --- |
| CHOPIN_DISABLE_MALI | 1 | Reject kbase probe before GPU initialization |
| CHOPIN_DISABLE_APU | 1 | Reject APUSYS userspace opens and skip MDLA/VPU init |
| CHOPIN_DISABLE_ADSP | 1 | Skip ADSP registration and firmware start, reject feature requests |
| CHOPIN_DISABLE_VRF12 | 0 | Request guarded VRF12 cleanup through the existing boot option |
| CHOPIN_DISABLE_BT | 0 | Block BTIF and blacklist the vendor bt_drv_6893 module |

For a baseline build use
`CHOPIN_DISABLE_MALI=0 CHOPIN_DISABLE_APU=0 CHOPIN_DISABLE_ADSP=0 make`.
Enable one change per build for power comparisons. Use separate output
directories and keep a known-good boot image. The radio options require
local recovery. The Wi-Fi supervisor loads bt_drv_6893 for shared calibration,
so blocking it can prevent remote access. Test the two radio options separately.
The kernel module blacklist option replaces any other value for that parameter.
Check the final boot command line and loaded modules.

On hardware, check dmesg for the chopin skip messages and unexpected errors,
verify Mali and ADSP devices are absent, and expect /dev/apusys to reject opens
with ENODEV. Check suspend and RTC wake, Wi-Fi reconnect, charging, thermals,
storage and Docker. Compare USB current at matched voltage and battery current
under the same workload. Check VRF12 regulator state separately. Roll back if
a required vendor client fails or idle draw increases.

## Boot power policy

The K10A panel nodes identify the board even with the display physically
disconnected. Hardware actions depend on the live tree, including any overlays
applied by the bootloader. A missing or mismatched mapping skips the associated
action. GPIO requests retain ownership until shutdown.

| Hardware | Headless behavior |
| --- | --- |
| Modem and SIM | CCCI retains the vendor first-boot shutdown and blocks subsequent starts. VPA and VSIM1/2 become eligible for late cleanup only after a successful boot ROM check, modem power-off, source-clock release and MD1 power status check. |
| GNSS, NFC and speakers | Hold the two external GNSS amplifier enables low and assert ST21 and shared CS35L41 resets on verified pins. Shared radio power, audio supplies and AP DMA remain under vendor control. |
| Fingerprint | Assert reset. Drop the inherited MT6360 LDO1 retention flags only when the overlay names it VFP and the Goodix SPI device is its sole supply consumer. An additional storage reference blocks the override. |
| Display and touch | Skip MediaTek DRM pipeline registration, including DSI and MIPI TX. Assert panel reset before lowering bias enable. For a matching unbound I²C client at 0x11 with a recognized bias state, turn off the backlight and sequence bias down. Leave VM18 and the generic 0x3e client alone. |
| Cameras | Assert the four sensor resets where the vendor pin states match. Allow cleanup of camera-only VCAMIO and retain normal WL2866D cleanup for sensor and panel supplies. |
| Media clocks | With `clk_ignore_unused`, inspect only selected TOPCKGEN imaging, video/JPEG and display PWM muxes. Each group requires both SPM status words to show its domains off. Skip prepared, enabled, critical, protected and orphaned clocks. Never walk clock banks inside powered-down engines. |

The MT6359P exception is restricted to unused rails without open regulator
handles, retention flags or unexpected supply references. It checks the enable
state and uses the existing regulator operations. PMIC hardware votes, shared
RF supplies and the charging policy remain under vendor control.

## Runtime policy

- Use tickless idle, MediaTek CPU idle and schedutil. The minimum upward
  frequency interval is 2 ms. Downscaling retains the vendor delay. Firmware
  controls deep idle eligibility and all CPU cores remain available.
- Initialize the MT6893 memory manager in its screen-off state once its QoS
  and firmware interfaces are ready. Suppress frame and touch boosts while
  leaving other bandwidth requests and dynamic DRAM scaling intact.
- When the corresponding engines are retained, prefer Mali coarse demand. Retained VPU, MDLA and audio DSP drivers use a 250 ms idle
  grace period with the vendor job, feature and power reference checks.
- Omit the phone sensor manager's real-time worker when the sensor stack
  and both hub transports are excluded. Preserve SCP, SSPM, ADC, battery
  and thermal monitoring. Periodic low-power diagnostics are off by default.
  The vendor logger interval and resource ratio controls remain available.

## Optional boot parameters

These options default to off. Leave them unset on a Wi-Fi-only installation
without a verified local recovery path. Firmware dependencies and access-point
buffering can affect connectivity.

| Kernel command line | Effect |
| --- | --- |
| `chopin.vrf12_off=1` | Include VRF12 in the guarded modem cleanup. The pinned PMIC policy normally requests this rail on. |
| `chopin.btif_off=1` | Reject BTIF opens before DMA or deep-idle changes. Bluetooth endpoints are already excluded. This additional restriction can affect proprietary WMT transport users. |
| `cfg80211.chopin_sta_ps=1` | Request station power save when the Wi-Fi driver supplies a power-management callback. The driver can reject the request and userspace can change it later. |

## Optional full device tree

The default build does not alter a full vendor DTB. For a separate copy of a
single version 17 K10A vendor tree, supply the extracted DTB at build time.

```sh
CHOPIN_PROFILE=headless CHOPIN_VENDOR_DTB=/path/to/vendor.dtb make
```

The build adds `chopin-headless.dtb` to the output and checksum manifest.
Only use artifacts listed in the current manifest. To generate the file
independently, run `./scripts/headless-dtb.sh vendor.dtb headless.dtb`.
The standalone command requires a new output path, Python 3 and fdtput.

The tool disables selected endpoints and removes boot retention from VFP
or panel DVDD2 only for known consumers. It preserves always-on properties
in the output DTB, regulator providers, shared buses, CONNSYS and Wi-Fi.
The kernel applies its separate VFP checks to the final live tree. Never
pass a bundle, boot image or community overlay to this tool.

The [kernel-only packaging guide](BOOT-IMAGE.md) preserves the original DTB.
Using a modified full tree is a separate packaging choice. Keep the original
kernel and full tree together for rollback.

## Hardware limits

This revision has no build or hardware validation. A reset asserted by the
kernel does not establish zero rail current. The bootloader or firmware may
retain scanout, radio, sensor, microphone bias or accelerator power. Actual
idle current, domain residency, vendor module compatibility, Wi-Fi reachability
and the behavior of protected peripherals require verification on the device.
