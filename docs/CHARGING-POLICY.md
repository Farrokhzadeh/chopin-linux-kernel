# Charging policy correction

Tracking: [issue #2](https://github.com/Farrokhzadeh/kernel_xiaomi_chopin_docker/issues/2).

The pinned Ares QC3 and PD/PPS policy workers previously enabled the primary
charger whenever a charge pump stopped, regardless of the manager's charging
permission. The QC3 worker was observed repeatedly enabling the primary power
path and charging circuit with a zero effective FCC vote and input suspension.

The candidate patch adds a manager permission query, respects input suspension
in power-path restoration, checks charge permission on pump entry and exit,
and fixes the cool-mode setter's inverted enable behavior. It retains the
stock thermal, current voting, voltage and safety timer mechanisms. The
manager remains responsible for reevaluating charging permission.

## Validation boundary

The patch was generated against exact upstream commit
`e42bf49925bc0eb8460d844823a1a06f10311fb9`. Forward/reverse `git apply --check`,
whitespace checks and shell syntax checks passed. Those checks are not a
kernel compilation or hardware test. Do not assume that the asynchronous
charging workers are race-free or that the patch is a complete fix until
tested on device.

Build on a native x86-64 Linux or WSL2 host, not the phone. See the README
for dependencies and build commands. For a candidate boot image, preserve
the existing ramdisk and complete DTB as described in BOOT-IMAGE.md. Retain
an untouched known-good boot path and do not flash both slots for testing.

## Hardware acceptance

- Verify boot, Wi-Fi module ABI, Docker, FUSE and recovery access.
- With a known-good QC3 adapter, verify charging below the configured lower
  threshold, transition to hold above the upper threshold, and resume.
- During charge-only hold verify the main power path is enabled, external
  input supplies the load, both direct charge pumps are stopped, and the
  main charger and fuel-gauge currents do not indicate sustained charge.
  Repeat under CPU load and across many policy worker cycles.
- Verify input suspend disables external delivery independently of a
  charge-only inhibit. Verify unplug/replug, non-QC 5 V and PD/PPS when
  available. Never simulate unsafe battery temperatures by overriding
  telemetry or disabling safety protection.
- Confirm all stock fault handling and hardware safety controls remain active.

Issue #2 stays open until hardware acceptance has passed.
