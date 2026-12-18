# Chopin Docker Kernel

Reproducible Linux 4.14 kernel build for the **POCO X3 GT / Redmi Note 10
Pro 5G** (`chopin`, MediaTek MT6891/MT6893), aimed at Debian 12 and Docker.

> **Thank you to [ChopinKernels](https://github.com/ChopinKernels) for the
> [original Android 12 kernel source](https://github.com/ChopinKernels/kernel_xiaomi_chopin_android_S).**
> This repository is a small build/configuration and compatibility layer on
> top of their work. It does not replace or claim authorship of that source.

The project downloads the pinned upstream source and Proton Clang 13, applies
vendor Wi-Fi compatibility and charging-policy patches, enables the required container options,
and produces traceable build artifacts. The large kernel tree and proprietary
Xiaomi modules are deliberately not redistributed here.

## What it provides

- Kernel release `4.14.186-ge42bf4992`
- Docker's generally necessary kernel options
- OverlayFS on an F2FS Debian root filesystem
- built-in FUSE filesystem support for userspace mounts (including MEGAcmd)
- IPv4/IPv6 NAT, bridge netfilter and basic IPVS support
- cgroup device, pids, CPU bandwidth, block I/O and perf controllers
- legacy cgroup v1 boot mode for Linux 4.14 compatibility
- compatibility exports required by Xiaomi's Android 12 Wi-Fi modules
- reproducible local, GitHub Actions and GitLab CI builds

The tested phone used Xiaomi vendor firmware `V14.0.6.0.TKPMIXM` (Android 12)
and Debian 12. Other vendor releases may expect a different private module ABI.

## Headless power optimization (planned)

The target is a low-power Debian/Docker server configuration that leaves unused
phone hardware off from boot, or power-gates it automatically when idle.
Implementation and hardware validation are tracked in
[issue #7](https://github.com/Farrokhzadeh/chopin-linux-kernel/issues/7).

| Subsystem | Planned policy |
|---|---|
| Cellular and SIM | Hardware power-down of unused modem, RF and SIM circuits |
| Wireless | Disable unused GPS/GNSS, Bluetooth, NFC and FM where fitted; retain working Wi-Fi and shared connectivity infrastructure |
| Display and input | Disable unused panel, backlight, display paths, touchscreen and fingerprint hardware; retain physical buttons and haptics |
| Camera and audio | Power down unused sensors, autofocus, ISP, flash, speakers, microphones and audio processing |
| Sensors | Disable unused motion, light and proximity functions; retain battery, thermal and safety sensors |
| SoC and kernel | Audit unused clocks, power domains, accelerators and debug overhead; optimize CPU/DRAM idle behavior and Wi-Fi power saving |

Changes must preserve USB/PD charging, battery management, thermal protection,
UFS storage, Wi-Fi/remote access, proprietary Wi-Fi ABI, container functionality
and watchdog/recovery. Shared supplies and shutdown dependencies must be checked
before disabling drivers. Validate each stage against repeatable input-current
and battery-current measurements, real-device boot tests and a known-good
rollback path. This is a roadmap, not a claim that these changes are already
implemented or hardware-tested.

## Quick build (Debian/Ubuntu)

Install dependencies:

```bash
sudo apt-get update
sudo apt-get install -y \
  bc bison build-essential ca-certificates cpio curl device-tree-compiler \
  flex git libelf-dev libssl-dev python3 rsync xz-utils
```

Build:

```bash
git clone https://github.com/Farrokhzadeh/chopin-linux-kernel.git
cd chopin-linux-kernel
make -j"$(nproc)"
```

The wrapper clones its pinned dependencies into `.work/` and writes results to
`dist/`. Override `JOBS`, `WORK_ROOT`, `OUT_DIR` or `DIST_DIR` when needed:

```bash
JOBS=8 WORK_ROOT=/fast-disk/chopin-work ./scripts/build.sh
```

Do **not** put Proton Clang's `bin` directory first in `PATH`. Its old host
linker cannot read modern glibc RELR sections. The script passes target tools
explicitly while leaving host utilities on the host toolchain.

## Build outputs

| File | Purpose |
|---|---|
| `Image` | Raw ARM64 kernel; use this when replacing `kernel` in a boot image |
| `Image.gz` | Compressed kernel |
| `Image.gz-dtb` | Community DTB appended form; not for the tested header-v2 boot image |
| `chopin.dtb` | Community overlay DTB; not a replacement for Xiaomi's full boot DTB |
| `kernel.config` | Effective configuration |
| `Module.symvers` | Exported symbol versions |
| `kernel.release` | Expected `uname -r` |
| `SHA256SUMS` | Artifact integrity hashes |
| `build.log` | Complete compiler output |

CI artifacts are **not directly flashable boot images**. The tested Debian boot
image uses Android boot header v2 with a separate full DTB and a custom
ramdisk. See [Boot image packaging](docs/BOOT-IMAGE.md).

## CI/CD

GitHub Actions runs on every branch push (including merges to `main`), pull
request and manual run. Non-main branches and pull requests build and verify
outputs; they upload temporary Actions artifacts but do not publish releases.

On `main`, the workflow builds and automatically publishes the raw kernel
artifacts and SHA256SUMS to [GitHub Releases](https://github.com/Farrokhzadeh/chopin-linux-kernel/releases)
without a separate CI verification step. Each build attempt gets its own
`v-main-<run>.<attempt>-<commit>` tag. No manual tag is needed. The build's
required configuration and kernel ABI safeguards remain in the build scripts.
Releases are not hardware-tested boot images.

GitLab can build this project too. `.gitlab-ci.yml` uses an Ubuntu 24.04
container and publishes `dist/` for 14 days. A shared runner needs roughly
20–30 GB free disk, several GB of RAM and up to three hours; runner limits and
clone bandwidth decide whether a specific GitLab plan is sufficient.

## Technical notes

Linux 4.14 lacks the cgroup-v2 device-BPF behavior expected by current runc.
With a unified hierarchy, containers failed at startup with:

```text
bpf_prog_query(BPF_CGROUP_DEVICE) failed: invalid argument
```

The built-in command line appends `systemd.unified_cgroup_hierarchy=0`, causing
systemd to mount the v1 controllers required by Docker. Bootloader arguments
are still retained because `CONFIG_CMDLINE_EXTEND=y` is used.

The Wi-Fi patch restores two Xiaomi/MediaTek private exports used by the vendor
modules. Its layout and cost are documented in
[Wi-Fi compatibility](docs/WIFI-COMPATIBILITY.md).

## MEGA FUSE mounts

`CONFIG_FUSE_FS=y` is included and enforced by the build configuration checker.
This enables the kernel side of FUSE; a working `/dev/fuse`, userspace FUSE
support and mount permissions are still needed. See
[MEGA FUSE setup and verification](docs/MEGA-FUSE.md). The GitHub Actions
runner cannot validate mount permissions on a real phone.

## Verify a running phone

```bash
uname -r
cat /proc/cmdline
findmnt -t cgroup,cgroup2
cat /proc/modules
sudo docker info
sudo docker run --rm hello-world
```

Expected essentials are release `4.14.186-ge42bf4992`, the legacy-cgroup flag,
v1 controller mounts, and all four connectivity modules loaded.

## Reproducibility and scope

Pinned inputs are in `SOURCE.lock`. The short upstream commit ID is verified
after cloning. `config/docker-required.config` is human-readable documentation;
`scripts/configure.sh` is the executable configuration source of truth, and
`scripts/verify-config.sh` fails if essential options disappear.

This is an enthusiast device kernel, not an official Xiaomi, Debian, Docker or
ChopinKernels release. Keep known-good boot images and an external recovery
path. Unlocking or flashing can erase data or make the device unbootable.

## License and credits

The overlay project is GPL-2.0-only. Downloaded components retain their own
licenses and copyright notices.

- Kernel source: [ChopinKernels/kernel_xiaomi_chopin_android_S](https://github.com/ChopinKernels/kernel_xiaomi_chopin_android_S), branch `S`, commit `e42bf4992`
- Compiler: [Proton Clang](https://gitlab.com/LeCmnGend/proton-clang), branch `clang-13`
- Container config reference: [Moby `check-config.sh`](https://github.com/moby/moby/blob/master/contrib/check-config.sh)

Special thanks again to the ChopinKernels maintainers and contributors: this
work exists because they published the device kernel source.


## Vendor logging

Selected repeated QC3 status messages and successful 5 V mode selections are rate-limited, preserving error and state-transition diagnostics. See [Vendor diagnostic volume](docs/VENDOR-LOGGING.md).

## Charging-policy changes

The charging-policy patch is intended to make charge-only inhibition and input suspension authoritative for QC3 and PD/PPS policy workers. The main build completed successfully and booted on Chopin on 2026-12-17. Initial 5 V USB hold passed; full QC3/PD/PPS and charging-transition acceptance remains outstanding. See [Charging policy validation](docs/CHARGING-POLICY.md).
