# 2. Source tree and build host

## 2.1 Host requirements

The build needs a case-sensitive filesystem, a path without spaces (the
top-level `Makefile` stops otherwise), and a normal user account. Do not run
it as root: some host packages refuse to configure as root, and a mistake in
an install step could write to the host.

The container used for this book:

```dockerfile
FROM debian:trixie
RUN apt-get update && apt-get install -y --no-install-recommends \
    build-essential clang flex bison g++ gawk gcc-multilib g++-multilib \
    gettext git libncurses-dev libssl-dev python3 python3-setuptools rsync \
    swig unzip zlib1g-dev file wget curl zstd xz-utils bzip2 patch perl \
    ca-certificates
RUN useradd -m -u 1000 build
USER build
WORKDIR /w
```

`include/prereq-build.mk` is the authoritative list. It runs before the
first build, checks each tool, and links the tools it accepts into
`staging_dir/host/bin`. That directory comes first in `PATH`, so later steps
use a known set of commands even on an unusual host. The result is cached
in the stamp `staging_dir/host/.prereq-build`. `FORCE=1` skips the failure,
not the problem.

Measured resources for the OpenWrt One build are in
[section 3.8](03-build-orchestration.md#38-a-measured-build).

## 2.2 Getting the source

```console
$ git clone https://git.openwrt.org/openwrt/openwrt.git
$ cd openwrt
$ git checkout v25.12.7
```

Build a release **tag** for a product, a release **branch**
(`openwrt-25.12`) to follow fixes, and `main` only for development.

Do not use a shallow clone for anything you ship. `scripts/getver.sh` counts
commits since a fixed "reboot" commit to compute the revision, for example
`r33553-be3d18fc70`. In a shallow clone the count is wrong, and the revision
is part of image metadata and of the `base-files` version.

## 2.3 Directories in Git

| Path | Content |
| --- | --- |
| `Makefile` | entry point, both passes |
| `rules.mk` | global variables: architecture, directories, compiler, install commands |
| `Config.in`, `config/` | top of the Kconfig tree and global options |
| `include/` | the build engine (`*.mk`) |
| `scripts/` | Perl, Python, and shell helpers, plus the Kconfig programs |
| `tools/` | recipes for host tools |
| `toolchain/` | recipes for binutils, GCC, libc, kernel headers, GDB |
| `target/linux/` | one directory per target, plus `generic/` |
| `target/sdk/`, `target/imagebuilder/`, `target/toolchain/` | kits built from the finished tree |
| `package/` | core packages: base system, boot loaders, kernel, firmware |
| `feeds.conf.default` | external package repositories |

`target/linux/` in 25.12.7 has 45 target directories in addition to
`generic/`. All of them use kernel 6.12.

## 2.4 Directories created by the build

![Where each directory comes from and who reads it](../diagrams/directories.svg)

| Path | Content | Safe to delete? |
| --- | --- | --- |
| `dl/` | downloaded archives, shared by all targets | yes, downloaded again |
| `feeds/` | checked-out feeds and their indexes | yes, run `feeds update` again |
| `package/feeds/` | symlinks to installed feed packages | yes, run `feeds install` again |
| `tmp/` | metadata, generated Kconfig, locks | yes, regenerated |
| `build_dir/host/` | host tools being built | yes |
| `build_dir/toolchain-*/` | toolchain being built | yes |
| `build_dir/target-*/` | packages, kernel, root filesystem | yes |
| `staging_dir/host/` | installed host tools | rebuilds everything |
| `staging_dir/toolchain-*/` | installed cross toolchain | rebuilds everything |
| `staging_dir/target-*/` | headers and libraries for packages (sysroot) | rebuilds packages |
| `staging_dir/hostpkg/` | host programs built by packages | rebuilds packages |
| `bin/` | images and package repositories | yes, but this is your output |
| `logs/` | per-package logs, with `CONFIG_BUILD_LOG` | yes |

Two directories confuse newcomers. `build_dir` is where things are
**compiled**; `staging_dir` is where things are **installed for other build
steps**. Nothing in `staging_dir` goes to the device.

### Directory names carry the ABI

`rules.mk` composes the names from the architecture, CPU, compiler version,
and C library:

```text
build_dir/toolchain-aarch64_cortex-a53_gcc-14.3.0_musl
staging_dir/target-aarch64_cortex-a53_musl
build_dir/target-aarch64_cortex-a53_musl/linux-mediatek_filogic
```

Two targets with the same CPU share the toolchain and the userspace
packages. Two targets with different CPUs do not collide, so one tree can
hold builds for several architectures.

## 2.5 Choosing how to work

A full source build is not always necessary.

| Need | Use | Compiles |
| --- | --- | --- |
| change packages or files in an image | ImageBuilder | nothing |
| compile your own package for a release | SDK | your package and its dependencies |
| change the kernel, toolchain, a core package, or a device | full tree | everything selected |

[Chapter 12](12-sdk-and-imagebuilder.md) covers the first two. Most product
teams use all three: a full tree for the platform, and the SDK and
ImageBuilder that *this same tree* produced for application work.

## 2.6 Keeping local changes

| Mechanism | Purpose |
| --- | --- |
| a branch or fork | changes to the tree itself |
| a private feed | your packages, versioned separately ([chapter 7](07-feeds.md)) |
| `files/` | files copied over the root filesystem |
| a seed configuration | your `.config` choices ([chapter 4](04-configuration.md)) |
| `scripts/env` | several named `.config` + `files/` sets |

`scripts/env new lab` creates an `env/` Git repository, moves `.config` and
`files/` into it, and leaves symlinks behind. Each environment is a branch;
`scripts/env switch` changes both at once. Kernel options can go in
`env/kernel-config`.
