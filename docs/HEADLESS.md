# Headless kernel configuration

The headless profile reduces phone-specific driver initialization while
retaining shared MediaTek power and connectivity infrastructure. Select it
with `CHOPIN_PROFILE=headless make` (the branch default); use
`CHOPIN_PROFILE=compatibility make` to restore the original driver policy.
The build retains the pinned vendor ABI/configuration safeguards.

The headless configuration is in `config/headless.config`, applied before
Kconfig dependency resolution. Its CCCI patch retains modem infrastructure,
runs the vendor first-boot shutdown sequence and refuses modem-start
requests; the WL2866D patch avoids the display-specific first-disable bypass.
The ordinary regulator framework remains responsible for unused supplies.
The profile removes selected driver initialization, not necessarily the
physical standby current of every peripheral.

## Full vendor device tree

The ordinary build output `chopin.dtb` remains a community overlay.
To prepare a copy of the full extracted vendor DTB for the headless profile:

```sh
./scripts/headless-dtb.sh dtb-original dtb-headless
```

The script only changes peripheral node status values, retaining controller
buses, regulator providers, modem infrastructure and shared connectivity.
It rejects an existing output path and requires characteristic nodes of the
full vendor tree. DTBO overlays applied by the bootloader may override status
values; the effective tree must be considered when packaging. Never apply this
to an entire boot image, DTB bundle or community overlay. Use the known-good
original full tree with the compatibility kernel.

## Boundaries

No unconditional regulator writes or blanket clock shutdowns are performed.
The external Wi-Fi/Bluetooth vendor modules, bootloader arguments,
GPS/Bluetooth/NFC physical shutdown dependencies, dedicated RF, fingerprint,
audio and camera rail state, CPU/DRAM scaling and shared clock gating require
board-level confirmation. The profile does not remove vendor GPU/DRM/CCCI
interfaces indiscriminately. The bootloader-supplied `clk_ignore_unused`
flag is deliberately retained pending a dependency audit. No power saving
or hardware compatibility is asserted until measured on a booted device.
