# Headless configuration

Use `CHOPIN_PROFILE=headless make` for a dedicated server without a display or
cellular service. The compatibility profile keeps the original driver selection.
Use separate output directories when retaining artifacts for both profiles.

## Kernel policy

- The [configuration fragment](../config/headless.config) excludes phone
  peripherals before Kconfig resolves dependencies. The effective settings
  appear in `dist/kernel.config`.
- CCCI retains its vendor first-boot power-down path. Headless mode blocks
  start and soft-start requests and checks the initial modem clock reference
  and register mapping before calling the platform shutdown path.
- The WL2866D driver allows normal regulator cleanup on the first disable.
  On Chopin the second WL2866D DVDD2 output supplies both panel variants.
- When the bootloader sets `clk_ignore_unused`, the MT6893 clock code limits
  cleanup to unclaimed camera timing and sensor interface muxes without
  children. Critical, prepared, orphaned and protected clocks are excluded.
- Schedutil waits at least 2 ms between upward frequency changes. This may
  affect burst latency. Downscaling retains the vendor transition delay.
  FPSGO releases its frame-related DDR boost request and leaves other
  bandwidth clients and dynamic memory scaling in control.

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

The tool disables selected device nodes and removes the boot-on flag from
VFP or panel DVDD2 only when their supply references match the known
consumers. It preserves always-on constraints, regulator providers, shared
buses and Wi-Fi. Missing references leave supply constraints unchanged.
The bootloader can apply further DTBO changes. Never pass a bundle, boot
image or the community overlay to this tool.

The [kernel-only packaging guide](BOOT-IMAGE.md) preserves the original DTB.
Using a modified full tree is a separate packaging choice. Keep the original
kernel and full tree together for rollback.

## Hardware limits

The profile has not been built or hardware-validated. Driver selection cannot
establish physical rail current. Vendor radio modules, firmware, shared RF
supplies and board-specific power domains may remain active. The profile
does not force shared regulators off, change charging limits or offline cores.
