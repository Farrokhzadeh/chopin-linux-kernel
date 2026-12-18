# Charging policy correction

Tracking: [issue #2](https://github.com/Farrokhzadeh/chopin-linux-kernel/issues/2).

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

## Device validation: 2026-12-17

The [main build](https://github.com/Farrokhzadeh/chopin-linux-kernel/actions/runs/50105309891)
from wrapper commit `796a22c1a051d2ba0c173a414bcd4111f0e77a76` completed successfully.
All seven build checksums passed. A MagiskBoot v31.1 repack booted on Chopin
with release `4.14.186-ge42bf4992`; the new charger permission symbol is
present, vendor connectivity modules loaded, Docker runs and FUSE is available.
At the observed 5 V USB hold operating point: FCC 0, both charge pumps inactive,
main and fuel-gauge battery current 0 mA, power path on, input suspend off,
external current about 90–93 mA. No repeated old QC3 enable loop was observed.
No kernel panic or failed systemd service was seen; vendor warnings remain.
This demonstrates a successful boot and initial 5 V hold, not full QC3/PD
acceptance. Load transitions, reconnect, charge/resume and fast charging
remain to be verified.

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

## Coordinated hold-input candidate (issue #2)

Patch 0004 separates intentional charge-only hold from other FCC inhibits. For a recognized 5 V DCP/QC3 source it permits up to 500 mA input, bounded by the stock board, thermal and cached AICL limits, only after checking that the main charger and pumps are off and the existing power path is enabled. It withdraws that temporary setting on loss of eligibility. No charging enable, voltage negotiation or protection register is added. PD/PPS contract-aware hold supply is deliberately not enabled by this candidate; it remains an acceptance item. The QC3 and PD exits no longer write 3 A while manager charging is inhibited.

After applying all patches to the pinned tree, run `python3 tests/check-hold-policy.py /path/to/patched/kernel` from the wrapper. The test compiles the actual hold helper with mocked charger operations; it cannot establish electrical safety or verify asynchronous worker races. Hardware acceptance and authorized recovery-ready flash remain required. A 500 mA ceiling may still be insufficient during heavy load.

### First coordinated candidate hardware result

The release v-main-17.1-0631ccdd7812 booted successfully; initial ordinary USB hold was stable, but QC3 hold did not restore sufficient input. Source review confirmed the MT6360 driver omitted its `.is_enabled` callback, so the manager correctly rejected an unsupported primary charge-state read. Patch 0005 wires the existing read-only CHG_EN accessor into that callback and avoids redundant AICR writes that may toggle automatic AICC. The primary-off verification remains mandatory. Repeat physical validation before declaring issue #2 fixed.

Patch 0006 also requires the QC policy worker to confirm a recognized, inhibited, 5 V switch/entry state before the manager can increase system input. Disconnect, pump tuning and QC fault-stop invalidate that permission. Both the manager and QC readiness predicates are exercised by the exact-source mocked regression test, including failed readbacks, fault-stop, reconnect and retained lower input current. Rate-limited transition diagnostics distinguish withheld input from a successful AICR update. Ordinary USB-PD was observed stable under moderate load; its existing contract policy is not changed by this QC-specific handoff. All hardware acceptance still remains required.

### Fixed USB-PD reconnect candidate

The 0006 release supplied roughly 6.4 W during an eight-core load test on
fixed 5 V PD without measurable battery discharge, but after reconnecting
the adapter the primary AICR remained at 100 mA. The global PDC profile cache
was not invalidated by the manager's per-instance plugout reset.

Patch 0007 invalidates that cache on detach/hard reset and retries failed
profile requests. It prevents the PDC setup path from raising input current
when charge permission is inhibited. For explicit negotiated fixed 5 V PD
only, the existing manager hold path can restore input up to 1.5 A (7.5 W
nominal), further capped by the actual contract, board, thermal, AICL and
dynamic MIVR limits. All existing health, pump-off, primary-off, power-path
and input-suspend checks remain in place. A lower current is not repeatedly
overridden while hold remains active. PPS and QC3 are not expanded by this
patch.

The existing host test entrypoint now exercises fixed PD hold and the PDC
cache using the actual patched functions with mocked hardware. Compilation,
reconnect on the original PD charger, repeated load testing and hardware
charge/resume validation are required before issue #2 can be closed. QC3
hardware validation is deferred at the owner's request; the existing QC3
patches remain intact.
