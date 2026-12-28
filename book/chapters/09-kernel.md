# 9. The kernel

OpenWrt uses one long-term kernel series per release for almost all targets.
In 25.12 this is Linux 6.12 for all 45 targets. The kernel source is not in
the repository. The repository holds patches, extra files, and
configuration fragments.

## 9.1 Version selection

`target/linux/generic/kernel-6.12` is the single place for the version:

```make
LINUX_VERSION-6.12 = .122
LINUX_KERNEL_HASH-6.12.122 = 9996dbb27157f37ead16b49d64fef540a5a49e87165aeb129dd088d1dfc18f3a
```

A target selects the series with `KERNEL_PATCHVER:=6.12`. During a
transition, `KERNEL_TESTING_PATCHVER` names the next one, and
`CONFIG_TESTING_KERNEL` activates it.

## 9.2 From archive to patched tree

![Assembly of the kernel source tree](../diagrams/kernel-prepare.svg)

`Kernel/Prepare` runs these steps in `build_dir/target-*/linux-<board>_<subtarget>/`:

1. Unpack the archive.
2. Copy `target/linux/generic/files/`, then the target's `files/` and
   `files-6.12/` directories, over the tree.
3. Apply the patch directories in this order:

| Directory | Patches in 25.12.7 | Content |
| --- | ---: | --- |
| `generic/backport-6.12` | 272 | accepted upstream in a later version |
| `generic/pending-6.12` | 153 | sent upstream, or suitable for it |
| `generic/hack-6.12` | 57 | specific to OpenWrt |
| `<target>/patches-6.12` | 152 for `mediatek` | specific to the target |

The three generic directories separate patches **by their future**. A
backport disappears at the next kernel series. A pending patch should become
a backport. A hack stays and must be ported every time. Put your own patches
in the right directory, with a complete commit message; whoever does the
next kernel update will need it.

Within a directory, the number prefix gives the order and the subject.
`target/linux/generic/PATCHES.md` defines the ranges, for example `4xx` for
MTD and `6xx` or `7xx` for networking.

## 9.3 Files or patches?

The `files/` directories are for **new** files: drivers and device trees.
Changes to existing files must be patches. A complete copy of an existing
file in `files/` would silently undo upstream fixes in the next update.

`target/linux/generic/files/` contains OpenWrt's own drivers, such as the
MTD partition splitters (`mtdsplit`) that find the root filesystem behind
the kernel in a firmware partition.

## 9.4 Kernel configuration

The kernel's `.config` is assembled from these parts. Later entries win:

| Order | Source |
| --- | --- |
| 1 | `target/linux/generic/config-6.12` (7816 lines) |
| 2 | the target's `config-6.12` |
| 3 | the subtarget's `config-6.12` |
| 4 | `env/kernel-config`, if you use `scripts/env` |
| 5 | `CONFIG_KERNEL_*` symbols of the OpenWrt configuration |
| 6 | `KCONFIG` fields of the selected kernel module packages |

The generic file answers **every** question of the kernel's Kconfig, mostly
with "is not set". Target files list only differences. The kernel is then
built with `FAIL_ON_UNCONFIGURED=1`: a new symbol without an answer stops
the build instead of waiting for input or taking a default. After a kernel
update or a new option, you will see an error of this type and have to add
the missing symbols.

![Object model of the kernel configuration](../diagrams/kernel-config.svg)

### Editing

```console
$ make kernel_menuconfig CONFIG_TARGET=subtarget
$ git diff target/linux/
```

`CONFIG_TARGET` selects the file that receives the changes:

| Value | File |
| --- | --- |
| `target` | the target's file |
| `subtarget` | the subtarget's file |
| `subtarget_target` | the target's file, with the subtarget's settings applied before it |
| `env` | `env/kernel-config` |

Only the difference from the other fragments is saved. Editing
`build_dir/.../linux-6.12.122/.config` has no lasting effect.

Do not add an option to a target file only because one package needs it. Use
the package's `KCONFIG` field.

## 9.5 Build steps

The kernel is built in two phases, at different times of `make world`:

| Phase | Trigger | Result |
| --- | --- | --- |
| modules | `target/linux/compile`, before packages | `vmlinux` once, all `.ko` files, device trees |
| image | `target/linux/install`, after packages | final kernel image, initramfs, firmware images |

The second phase exists for two reasons. The initramfs image contains the
finished root filesystem. And with `CONFIG_STRIP_KERNEL_EXPORTS`, the symbol
export table can be reduced to the symbols that some module uses, which is
known only after all modules are built.

Useful single steps:

```console
$ make target/linux/{clean,prepare} V=s       # unpack and patch only
$ make target/linux/dtb V=s                   # device trees only
$ make target/linux/compile V=s
$ make target/linux/install V=s               # images only
```

## 9.6 Vermagic

`include/kernel-defaults.mk` computes a hash over the enabled options:

```make
grep '=[ym]' $(LINUX_DIR)/.config.set | LC_ALL=C sort | $(MKHASH) md5 > $(LINUX_DIR)/.vermagic
```

The hash becomes part of the version of the `kernel` package. Every `kmod-`
package depends on that exact version (see
[section 8.4](08-kernel-modules.md#84-version-binding)).

For official x86/64 builds of 25.12.7 the hash is
`4ccadfe0a10b67abfe7925d582844108`. A self-built image has the same value
only if the enabled options are identical. Because `KCONFIG` of every
selected package takes part, even a build with the same target files differs
as soon as it selects fewer or more kernel modules.

Three ways to keep modules installable:

| Goal | Method |
| --- | --- |
| use official modules | build images with the ImageBuilder, which contains the official kernel |
| the same, from source | start from the official `config.buildinfo`, which selects all modules, and add no kernel option |
| own kernel | host your own repository, with all modules from the same build |

Do not edit the hash to force a match. The dependency exists to prevent
modules from being loaded into a kernel with different structure layouts.

## 9.7 Developing kernel patches

```console
$ make target/linux/{clean,prepare} V=s QUILT=1
$ cd build_dir/target-*/linux-mediatek_filogic/linux-6.12.122
$ quilt push -a
$ quilt new platform/999-my-fix.patch
$ quilt edit drivers/net/ethernet/mediatek/mtk_eth_soc.c
$ quilt refresh
$ cd -
$ make target/linux/update V=s
```

The prefix of the patch name selects the destination: `generic-backport/`,
`generic/` (pending), `generic-hack/`, or `platform/` for the target.

`make target/linux/refresh V=s` rebases all patches onto the current
version. Refresh after each kernel update, and review the diff: a patch that
applies with fuzz may have landed in the wrong function.

For longer work, use a Git tree. `CONFIG_EXTERNAL_KERNEL_TREE` builds an
existing kernel directory, and `CONFIG_KERNEL_GIT_CLONE_URI` clones one.
OpenWrt patches are **not** applied in these modes; your tree must contain
those that it needs.

## 9.8 Real-time kernels

PREEMPT_RT has been part of mainline Linux since version 6.12, so no
external patch set is needed. The generic configuration contains:

```text
CONFIG_PREEMPT_NONE=y
# CONFIG_PREEMPT_RT is not set
```

OpenWrt has no menu entry for it. To enable it, change the preemption model
with `make kernel_menuconfig CONFIG_TARGET=subtarget`. Consequences:

* The hash changes, so you need your own module repository.
* Forwarding throughput drops, because interrupt handlers run in threads.
* Drivers and OpenWrt's network patches receive little testing with
  PREEMPT_RT. Run your own load tests with lock debugging enabled.
* Hardware flow offload bypasses the CPU, so packets handled by it are not
  affected by the scheduler.

Measure with `cyclictest` under realistic network load before and after the
change. If only one task needs bounded latency, first try interrupt
affinity, thread priorities, and `isolcpus` on the standard kernel. This
book did not test an RT build.
