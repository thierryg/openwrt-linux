# 4. Configuration and metadata

One file, `.config`, holds every choice: target, devices, packages,
toolchain options, and image formats. This chapter explains where the menu
comes from, how a selection becomes a Make dependency, and how to keep a
configuration under version control.

## 4.1 The metadata pipeline

Most of the menu is generated. No file in Git lists all packages.

![From Makefiles to .config and Make dependencies](../diagrams/metadata-pipeline.svg)

1. `include/scan.mk` finds every `Makefile` that calls `BuildPackage`,
   `KernelPackage`, or `BuildTarget`.
2. It runs each one with `DUMP=1`. In that mode the macros print metadata
   and define no build rules.
3. The output is cached per directory in `tmp/info/` and merged into
   `tmp/.packageinfo` and `tmp/.targetinfo`.
4. `scripts/package-metadata.pl` and `scripts/target-metadata.pl` convert
   the merged files into Kconfig fragments and Make fragments.
5. `Config.in` includes the fragments, and `scripts/config/mconf` shows the
   menu.

| Generated file | Read by | Purpose |
| --- | --- | --- |
| `tmp/.config-package.in` | Kconfig | one symbol per binary package |
| `tmp/.config-target.in` | Kconfig | targets, subtargets, devices, default packages |
| `tmp/.config-feeds.in` | Kconfig | which feeds appear in the image's repository list |
| `tmp/.packagedeps` | `package/Makefile` | which directories to build, and their order |
| `tmp/.packageauxvars` | `include/feeds.mk` | subdirectory and ABI version of each package |
| `tmp/.packageusergroup` | `include/package-pack.mk` | users and groups that packages request |

This is the record that dropbear produces, slightly shortened:

```text
Package: dropbear
Menu: 1
Version: 2026.95-r2
Depends: +libc +USE_GLIBC:libcrypt-compat +DROPBEAR_ZLIB:zlib
Provides: @dropbear-any
Section: net
Category: Base system
Title: Small SSH2 client/server
Source: dropbear-2026.95.tar.bz2
License: MIT
CPE-ID: cpe:/a:dropbear_ssh_project:dropbear_ssh
Type: ipkg
```

`Type: ipkg` is a historical name for "normal package"; the result is an
`.apk` file. From this record the scripts generate the build rule:

```make
package-$(CONFIG_PACKAGE_dropbear) += network/services/dropbear
$(curdir)/network/services/dropbear/compile += $(curdir)/libs/toolchain/compile \
	$(if $(CONFIG_DROPBEAR_ZLIB),$(curdir)/libs/zlib/compile) ...
```

`package-y` and `package-m` are therefore lists of **directories** to
build. One selected binary package causes its whole source directory to be
built.

### When a package does not appear in the menu

If the dump of a Makefile fails, the build prints
`ERROR: please fix .../Makefile` and writes the reason to
`logs/<dir>/dump.txt`. The package disappears from the menu. Other causes
are an unmet `@` dependency, or a feed that was updated but not installed.
You can run the dump by hand:

```console
$ make -C package/hello-ubus DUMP=1 TOPDIR=$PWD V=s
```

If the metadata looks stale, `rm -rf tmp` is always safe.

## 4.2 Tristate values

| Value | Menu | Meaning |
| --- | --- | --- |
| `y` | `<*>` | build and install into the image |
| `m` | `<M>` | build the package file only |
| unset | `< >` | do not build, unless another package needs it |

`m` is right for packages that users install later, and in CI jobs that
only have to prove that something compiles.

## 4.3 Dependencies in menus

`DEPENDS` in a package recipe becomes `select` or `depends on` in Kconfig:

| Syntax | Kconfig | Meaning |
| --- | --- | --- |
| `+foo` | `select PACKAGE_foo` | selecting this package selects `foo` |
| `foo` | `depends on PACKAGE_foo` | hidden until `foo` is selected |
| `@FOO` | `depends on FOO` | hidden until the symbol `FOO` is set |
| `+@FOO` | `select FOO` | sets the symbol `FOO` |
| `+COND:foo` | `select PACKAGE_foo if COND` | only when `COND` is set |
| `@(A\|\|B)` | `depends on (A\|\|B)` | expression on symbols |

Prefer `+` for libraries and kernel modules. Use `@` for hardware or
architecture limits, such as `@TARGET_x86_64` or `@PCI_SUPPORT`.

`select` does not check the dependencies of what it selects. This is a
Kconfig property. `package-metadata.pl` works around it by copying the
dependencies of each selected package into the selecting one. Hand-written
`Config.in` files do not get this treatment.

## 4.4 Targets, devices, and default packages

Choosing a device sets a chain of symbols:

```text
CONFIG_TARGET_mediatek=y
CONFIG_TARGET_mediatek_filogic=y
CONFIG_TARGET_mediatek_filogic_DEVICE_openwrt_one=y
```

The generated entry for the device selects its default packages. The start
of the entry for the OpenWrt One:

```text
config TARGET_mediatek_filogic_DEVICE_openwrt_one
	bool "OpenWrt One"
	depends on TARGET_mediatek_filogic
	select DEFAULT_base-files
	select DEFAULT_ca-bundle
	select DEFAULT_dnsmasq
	select DEFAULT_dropbear
	select DEFAULT_firewall4
	select DEFAULT_fitblk
	...
	select DEFAULT_kmod-phy-airoha-en8811h
```

`PACKAGE_x` has `default y if DEFAULT_x`. The list is the sum of four
sources: the global defaults in `include/target.mk`, the set for the device
type (`router` by default), `DEFAULT_PACKAGES` of the target and subtarget,
and `DEVICE_PACKAGES` of the device. A leading minus, as in `-wpad-basic-mbedtls`,
removes a package inherited from an earlier list.

A default applies only while the user has not decided. An existing `.config`
stores a decision for every package. If you switch an existing `.config` to
another device, old choices remain. Start from a seed file when you change
targets.

### Several devices in one build

`CONFIG_TARGET_MULTI_PROFILE=y` allows you to select several devices of one
subtarget. With `CONFIG_TARGET_PER_DEVICE_ROOTFS=y`, each device gets its
own root filesystem with its own `DEVICE_PACKAGES`. Without it, all devices
share one root filesystem, which contains the union of the packages.

## 4.5 Seed files

A complete `.config` has thousands of lines, and most of them are defaults.
Store only the differences. The configuration used for the full build in
this book has six lines:

```text
CONFIG_TARGET_mediatek=y
CONFIG_TARGET_mediatek_filogic=y
CONFIG_TARGET_mediatek_filogic_DEVICE_openwrt_one=y
CONFIG_DEVEL=y
CONFIG_BUILD_LOG=y
CONFIG_JSON_CYCLONEDX_SBOM=y
```

```console
$ cp configs/openwrt-one.seed .config
$ make defconfig                       # expand to a full .config
$ make menuconfig                      # change something
$ scripts/diffconfig.sh > configs/openwrt-one.seed
```

**Check the result of `make defconfig`.** Kconfig silently drops symbols
that do not exist or whose dependencies are not met. A misspelled package
name does not cause an error. In CI, compare:

```sh
# Fail if any requested symbol was dropped.
grep '=[ym]$' configs/openwrt-one.seed | while read -r line; do
	grep -qxF "$line" .config || { echo "dropped: $line"; exit 1; }
done
```

The build writes the same kind of file to `bin/targets/.../config.buildinfo`.
OpenWrt publishes it for every release, so you can start from the official
configuration.

## 4.6 Kernel configuration

The kernel has its own Kconfig and its own files; see
[section 9.4](09-kernel.md#94-kernel-configuration). Two bridges exist
between the systems:

* symbols named `CONFIG_KERNEL_*` in the OpenWrt configuration are copied
  into the kernel configuration without the `KERNEL_` prefix;
* the `KCONFIG` field of a selected kernel module package is merged in.

## 4.7 Useful targets

| Command | Effect |
| --- | --- |
| `make menuconfig` / `nconfig` / `xconfig` | interactive editors |
| `make defconfig` | expand `.config`, accept defaults |
| `make oldconfig` | ask about new symbols |
| `make kernel_menuconfig` | edit the kernel configuration of the target |
| `make val.BUILD_DIR` | print a Make variable |
| `make var.BUILD_DIR` | the same, as a shell assignment |

`~/.openwrt/defconfig`, if it exists, provides your personal defaults for
new trees. Do not use it on CI machines: it makes builds depend on the home
directory.
