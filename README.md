# Chopin Linux Kernel

Build an ARM64 Linux kernel for Debian and Docker on the **POCO X3 GT**
and **Redmi Note 10 Pro 5G**. This repository packages configuration,
patches and build scripts for the [ChopinKernels Android 12 source](https://github.com/ChopinKernels/kernel_xiaomi_chopin_android_S).

[Releases](https://github.com/Farrokhzadeh/chopin-linux-kernel/releases) · [Boot image packaging](docs/BOOT-IMAGE.md) · [Headless configuration](docs/HEADLESS.md) · [Wi-Fi compatibility](docs/WIFI-COMPATIBILITY.md)

| Target | Details |
| --- | --- |
| Device | `chopin` · MediaTek MT6891/MT6893 |
| Kernel | Linux `4.14.186-ge42bf4992` · ARM64 |
| Toolchain | Proton Clang 13 |
| Reference system | Debian 12 · Xiaomi firmware `V14.0.6.0.TKPMIXM` |

## Build profiles

| Profile | Use |
| --- | --- |
| `headless` (default on this branch) | Server installations without a display or cellular service. Applies the [peripheral configuration](config/headless.config) and kernel power policy. |
| `compatibility` | Retains the original vendor peripheral configuration with the project's container and compatibility patches. |

The headless profile has not been built or validated on hardware. Keep a working
boot image and independent recovery access. Proprietary Wi-Fi modules must match
the vendor firmware and kernel ABI.

## Quick start

On Debian or Ubuntu, install the build dependencies and choose a profile.

```bash
sudo apt-get update
sudo apt-get install -y \
  bc bison build-essential ca-certificates cpio curl device-tree-compiler \
  flex git libelf-dev libssl-dev python3 rsync xz-utils

git clone --branch headless-power https://github.com/Farrokhzadeh/chopin-linux-kernel.git
cd chopin-linux-kernel
CHOPIN_PROFILE=headless make
```

For a compatibility build, run `CHOPIN_PROFILE=compatibility make`.
The scripts fetch dependencies into `.work/` and write artifacts to `dist/`.
Set `JOBS`, `WORK_ROOT`, `OUT_DIR` or `DIST_DIR` to change these defaults.
Keep the host toolchain first in `PATH` so the host linker can read modern
glibc RELR sections.

## Kernel features

- **Containers** — cgroup v1, namespaces, CPU bandwidth and block I/O controls,
  OverlayFS on F2FS, bridge netfilter, IPv4/IPv6 NAT and basic IPVS support.
- **Storage** — built-in FUSE for userspace filesystems, including
  [MEGAcmd mounts](docs/MEGA-FUSE.md).
- **Connectivity** — vendor Wi-Fi symbol exports for Xiaomi Android 12 modules.
- **Power management** — [charging policy](docs/CHARGING-POLICY.md) for charge
  inhibition and input suspension, with [rate-limited vendor logs](docs/VENDOR-LOGGING.md).

The kernel appends `systemd.unified_cgroup_hierarchy=0` while retaining
bootloader arguments. This avoids the cgroup v2 device-BPF incompatibility
between Linux 4.14 and current container runtimes.

## Artifacts and installation

**Raw kernel artifacts cannot be flashed directly to a boot partition.**
Follow the [boot image guide](docs/BOOT-IMAGE.md) to preserve the installation's
ramdisk, boot metadata and full vendor device tree.

| Output | Purpose |
| --- | --- |
| `Image` | Raw kernel for repacking the Android header-v2 boot image |
| `Image.gz`, `Image.gz-dtb` | Compressed kernel and community DTB variant |
| `chopin.dtb` | Community overlay only. Never substitute it for the full vendor DTB. |
| `chopin-headless.dtb` | Optional full-tree derivative when [a standalone vendor DTB is supplied](docs/HEADLESS.md) |
| `kernel.config`, `kernel.release`, `Module.symvers` | Resolved configuration, release and exported symbol versions |
| `SHA256SUMS`, `build.log` | Artifact hashes and compiler output |

## Source and license

[Source inputs](SOURCE.lock) identify the upstream revision and compiler branch.
The [configuration script](scripts/configure.sh) applies the selected profile
before Kconfig resolves dependencies. The upstream tree and proprietary
Xiaomi modules are downloaded separately or supplied by the installation.

This independent project is licensed under [GPL-2.0-only](LICENSE). Credit goes
to [ChopinKernels](https://github.com/ChopinKernels) for the original kernel,
[Proton Clang](https://gitlab.com/LeCmnGend/proton-clang) for the compiler and
[Moby](https://github.com/moby/moby/blob/master/contrib/check-config.sh) for
the container configuration reference.
