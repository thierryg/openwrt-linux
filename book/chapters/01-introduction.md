# 1. Introduction and architecture

OpenWrt is a Linux distribution for embedded network devices, and it is also
the build system that produces it. This book is about the build system. It
follows the source tree file by file, from the first line of the top-level
`Makefile` to the bytes written to flash.

Every statement about the code was checked against one release:

| Item | Value |
| --- | --- |
| Release | OpenWrt 25.12.7, tag `v25.12.7` |
| Commit | `9b2171e9c4934faed2e074f9075c26686b55b505` |
| Kernel | Linux 6.12.122 |
| Toolchain | GCC 14.3.0, binutils 2.44, musl 1.2.5 |
| Package manager | apk (`.apk`, `packages.adb`) |

Other releases differ in the details. [Section 1.5](#15-what-changed-if-you-know-older-openwrt)
lists what changed for readers who know OpenWrt from older documents.

## 1.1 Who this book is for

You are an embedded Linux engineer. You know C, shell, GNU Make, the kernel
build, and what a bootloader does. You want to build OpenWrt for a product,
port a board, package an application, or run OpenWrt builds in CI, and you
want to know *why* the build does what it does when it does something
unexpected.

Commands that start with `$` run on the build host. Commands that start with
`#` run on the target. Unless stated otherwise, paths are relative to the
top of the OpenWrt tree.

## 1.2 What the build system does

OpenWrt stores almost no third-party source code. The tree holds recipes,
patches, configuration, and a small amount of first-party code. From these
the build:

1. builds its own host tools (`tools/`);
2. builds a cross toolchain (`toolchain/`);
3. builds the kernel and its modules (`target/linux/`);
4. builds packages (`package/` and feeds);
5. installs the selected packages into a root filesystem;
6. assembles one firmware image per device.

![The build system from configuration to artifacts](../diagrams/architecture.svg)

Three design decisions explain most of what follows.

**Everything is a package.** The kernel, libc, `/etc/inittab`, and your
application are all packages. The root filesystem is the result of running a
real package manager against a local repository. No step copies files
"directly" into the image, apart from the `files/` overlay described in
[chapter 11](11-rootfs-and-images.md).

**Metadata comes before compilation.** Each package and target `Makefile` is
first run in *dump* mode, where it prints a description of itself. The build
turns these descriptions into the Kconfig menu and into Make dependencies.
A mistake in metadata therefore appears long before a compiler runs.

**Stamps record progress.** Steps end by touching a file such as `.built`.
Whether a step runs again depends on those files and on hashes in their
names. Most "why did it not rebuild?" questions are stamp questions.

## 1.3 OpenWrt, Buildroot, and Yocto

OpenWrt started from Buildroot in the 2000s and still shares its vocabulary:
`menuconfig`, `package/`, `dl/`. The engines have little in common today.

| Topic | OpenWrt | Buildroot | Yocto Project |
| --- | --- | --- | --- |
| Engine | GNU Make macros, Perl, shell | GNU Make | BitBake (Python) |
| Configuration | Kconfig, one `.config` | Kconfig, one `.config` | layers, `local.conf`, distro and machine files |
| Unit of work | package `Makefile`, `DEVICE` recipe | package `.mk` | recipe `.bb`, task |
| Package manager on target | apk, always used to build the rootfs | none by default | optional (rpm, deb, ipk) |
| Prebuilt kits | SDK, ImageBuilder, toolchain | SDK (toolchain) | SDK, eSDK, shared state |
| Artifact cache | downloads, ccache, published packages | downloads, ccache | shared state cache |
| Primary scope | routers, access points, gateways | any small system | any system, large teams |
| Runtime | procd, ubus, UCI, netifd | free choice | free choice |

Choose OpenWrt when the product is a network device and you want its runtime:
UCI configuration, netifd, firewall4, LuCI, field-installable packages, and
upstream support for several thousand router models. The table describes
general properties; it is not a benchmark.

## 1.4 The object model

GNU Make has no objects, yet the code reads like a class hierarchy. A macro
such as `BuildPackage` acts as a constructor, `define` blocks act as method
overrides, and `Default` blocks act as a base class.

![Object model of the build system](../diagrams/object-model.svg)

| Concept | Declared with | Instantiated by | Defined in |
| --- | --- | --- | --- |
| Host tool | `Host/*` blocks | `HostBuild` | `include/host-build.mk` |
| Source package | `PKG_*` variables, `Build/*` | including `package.mk` | `include/package.mk` |
| Binary package | `Package/<name>` | `BuildPackage` | `include/package.mk`, `package-pack.mk` |
| Kernel module | `KernelPackage/<name>` | `KernelPackage` | `include/kernel.mk` |
| Target | `BOARD`, `ARCH`, `FEATURES` | `BuildTarget` | `include/target.mk` |
| Device | `Device/<name>` | `TARGET_DEVICES` | `include/image.mk` |
| Image step | `Build/<command>` | a pipeline in `IMAGE/<file>` | `include/image-commands.mk` |

One *source package* produces one or more *binary packages*. A *target* has
*subtargets*, and a subtarget has *devices*. Keep these three relations in
mind; the directory names in `build_dir/` and `bin/` follow them.

## 1.5 What changed if you know older OpenWrt

Much of the documentation on the Internet describes systems that no longer
exist. The differences that matter most in 25.12:

| Older documents say | In 25.12.7 |
| --- | --- |
| `opkg`, `.ipk`, `Packages.gz` | apk, `.apk`, `packages.adb`. The opkg code path still exists behind `CONFIG_USE_APK=n` |
| uClibc | musl by default; glibc is optional |
| `ar71xx`, `profiles/*.mk` | `ath79`, `Device/<name>` recipes with device trees |
| `package/kernel/modules/` | `package/kernel/linux/modules/*.mk` |
| `PKG_MD5SUM` | `PKG_HASH` and `PKG_MIRROR_HASH` (SHA-256) |
| `svn checkout`, Trac | Git |
| `firewall3`, iptables | `firewall4`, nftables |
| `/etc/functions.sh` | `/lib/functions.sh` |
| `ifname` in network UCI for switches | DSA ports and `br-lan` bridge devices |

## 1.6 How the examples were run

Commands and output in this book are real unless a passage says otherwise.
They come from three environments, all running in a Debian 13 container:

* a **full source build** of 25.12.7 for the OpenWrt One
  (`mediatek/filogic`, ARM Cortex-A53);
* the official **SDK** for `x86/64`, used to compile the two packages in
  [`examples/`](../../examples);
* the official **ImageBuilder** for `x86/64`, whose images were booted and
  upgraded in QEMU.

No image was flashed to physical hardware for this book. Passages about
flash programming, U-Boot, and serial recovery are based on the source code
and say so.
