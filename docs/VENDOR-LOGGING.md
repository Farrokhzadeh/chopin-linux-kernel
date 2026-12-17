# Vendor kernel diagnostic volume

The upstream QC3 worker continuously reads status and reports routine
telemetry as errors through a vendor `pr_debug` alias. The xmusb350
5 V mode selection also reports success repeatedly at error severity.

`0003-chopin-limit-vendor-poll-logging.patch` limits selected routine QC3
status and successful 5 V mode-selection messages to one informational
message per callsite per minute. VBUS error-status output, all explicit
failure branches, alarms, state transitions and other charger diagnostics
are preserved. The patch changes logging only, not the charge policy,
voltage, current, timing, register operations or power-path controls.

The existing Android vendor WLAN module has a separate runtime debug mask;
see the rootfs documentation for its warning/error-only setting. Do not
disable kernel debug facilities globally or filter all kernel errors to
address a handful of noisy sites.

Validation:
- Apply after the existing charging-inhibit patch and repeat the patch
  reverse-check to ensure subsequent local builds remain usable.
- Build and run the existing CI output/config verification.
- On a device with a known-good rollback image, compare equal-duration
  kernel journal samples under the same charger and network conditions.
  Check boot, Wi-Fi, normal charge/hold/resume and that real charger faults
  remain observable without inducing an unsafe condition.
- The new kernel build is not hardware-validated until actually booted.
