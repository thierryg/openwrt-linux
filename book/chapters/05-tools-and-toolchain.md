# 5. Host tools and toolchain

## 5.1 Host tools

`tools/` builds the programs that run on your machine during the build:
autoconf, CMake, Meson, Ninja, squashfs tools, `mkimage`, mtd-utils, quilt,
fakeroot, and others. Building them, rather than using the distribution's
copies, removes one of the largest sources of differences between hosts.

Some tools are built only when needed:

| Tool | Condition |
| --- | --- |
| `gmp`, `mpfr`, `mpc` | a toolchain is built (not an external one) |
| `ccache` | `CONFIG_CCACHE` or SDK |
| `llvm-bpf` | `CONFIG_USE_LLVM_BUILD` |
| `mold` | `CONFIG_USE_MOLD` |
| `lzma-old`, `squashfs3-lzma` | `ath79` |
| `liblzo`, `lzop`, `lz4`, `bzip2` | the matching initramfs compression, or SDK |

The order matters at the start. An archive cannot be unpacked before `tar`,
`zstd`, and `patch` exist, so `tools/Makefile` defines a small core
(`libdeflate`, `patch`, `tar`, `zstd`, on top of `flock` and `sed`) on which
every other tool depends. You can see it in the first lines of any build:

```text
 make[3] -C tools/libdeflate compile
 make[3] -C tools/flock compile
 make[3] -C tools/zstd compile
 make[3] -C tools/sed compile
```

A tool recipe uses `include/host-build.mk`. It mirrors the package engine
with `Host/` in place of `Build/`:

```make
include $(TOPDIR)/rules.mk

PKG_NAME:=mytool
PKG_VERSION:=1.2
PKG_SOURCE:=$(PKG_NAME)-$(PKG_VERSION).tar.xz
PKG_SOURCE_URL:=https://example.com/releases
PKG_HASH:=<sha256>

include $(INCLUDE_DIR)/host-build.mk

define Host/Install
	$(INSTALL_BIN) $(HOST_BUILD_DIR)/mytool $(STAGING_DIR_HOST)/bin/
endef

$(eval $(call HostBuild))
```

It also has to be added to `tools-y` in `tools/Makefile`. For a program that
only one package needs, use a package with `PKG_HOST_ONLY:=1` or a
`HostBuild` section inside the package instead. Such programs are installed
in `staging_dir/hostpkg`.

## 5.2 The cross toolchain

A cross toolchain turns C code into programs for another CPU **and another
C library**. OpenWrt builds binutils, GCC, the C library, and kernel headers
as one matched set.

![Toolchain bootstrap with musl](../diagrams/toolchain-bootstrap.svg)

GCC needs a C library to build its runtime libraries, and the C library
needs a compiler. The solution is to build GCC twice. The order for musl,
from `toolchain/Makefile`:

| Step | Directory | Result |
| --- | --- | --- |
| 1 | `binutils` | assembler and linker |
| 2 | `gcc/initial` | C compiler without a C library |
| 3 | `kernel-headers` | sanitized user-space kernel headers |
| 4 | `musl` | C library |
| 5 | `gcc/final` | C and C++ compilers with full runtime libraries |

glibc needs two more steps, `gcc/minimal` and `glibc/headers`, before
`gcc/initial`. `fortify-headers`, and optionally GDB, NASM, and mold, are
built alongside.

### Naming

```text
staging_dir/toolchain-aarch64_cortex-a53_gcc-14.3.0_musl/bin/aarch64-openwrt-linux-musl-gcc
```

The compiler's sysroot has two parts: libc and kernel headers are in the
toolchain directory, and libraries built by packages are in
`staging_dir/target-*/usr`. `rules.mk` passes both through `TARGET_CPPFLAGS`
and `TARGET_LDFLAGS`.

### Choosing versions

`CONFIG_TOOLCHAINOPTS` opens the version menus. In 25.12, GCC 12 to 15 are
selectable and 14.3.0 is the default. All packages in the official feeds are
built with the default. Another choice is supported but less tested, and
packages built with it must not be mixed with the official repository.

## 5.3 Target flags

This is the real compiler command for `hello-ubus`, with paths shortened:

```text
-Os -pipe -fno-caller-saves -fno-plt -fhonour-copts
-ffile-prefix-map=/w/sdk/build_dir/target-x86_64_musl/hello-ubus-1.0.0=hello-ubus-1.0.0
-ffunction-sections -fdata-sections -Wl,-z,max-page-size=4096
-Wformat -Werror=format-security -DPIC -fpic
-fstack-protector -D_FORTIFY_SOURCE=1
-Wl,-z,now -Wl,-z,relro -Wl,-z,pack-relative-relocs
```

| Group | Origin | Purpose |
| --- | --- | --- |
| `-Os`, `-mcpu=…` | `CONFIG_TARGET_OPTIMIZATION`, target's `CPU_TYPE` | size and CPU tuning |
| `-fhonour-copts` | OpenWrt patch to GCC | detects packages that ignore the flags they were given |
| `-ffile-prefix-map` | `iremap` in `rules.mk` | removes the build path from binaries. Without `CONFIG_REPRODUCIBLE_DEBUG_INFO`, `-fmacro-prefix-map` is used, which leaves the path in debug information |
| `-ffunction-sections` | `PKG_BUILD_FLAGS:=gc-sections` | lets the linker drop unused code |
| `-DPIC -fpic`, `-fstack-protector`, `_FORTIFY_SOURCE`, `relro` | `include/hardening.mk` | hardening, see [chapter 13](13-security.md) |

If a package needs a flag, append to `TARGET_CFLAGS` in its recipe after
including `package.mk`. If it breaks with a global flag, use
`PKG_BUILD_FLAGS` (`no-lto`, `no-gc-sections`, `no-mips16`) or the matching
hardening switch. Do not reset `TARGET_CFLAGS`.

## 5.4 musl

musl is small and strict. Common porting problems, and the usual fixes:

| Symptom | Cause | Fix |
| --- | --- | --- |
| `error.h`, `fts.h`, `argp.h` not found | glibc extensions | the `argp-standalone` or `musl-fts` package, or remove the use |
| implicit declaration of `basename` | the header declares only the POSIX version in `libgen.h` | include `<libgen.h>` |
| crash in a thread with large local arrays | small default thread stack | set the size with `pthread_attr_setstacksize` |
| `struct ethhdr` redefined | kernel and libc headers both define it | include only one of them |
| locale-dependent output differs | only `C.UTF-8` behavior is provided | do not depend on locales |

`time_t` is 64 bits wide on all architectures with musl, so user space is
ready for 2038. A binary interface or file format that stores a 32-bit time
is still a problem that you have to find yourself.

## 5.5 External and prebuilt toolchains

`CONFIG_EXTERNAL_TOOLCHAIN` makes the build use an existing toolchain.
`scripts/ext-toolchain.sh` inspects it and can write the matching
configuration:

```console
$ ./scripts/ext-toolchain.sh --toolchain /opt/toolchain \
      --overwrite-config --config mediatek/filogic
```

The safest candidate is the toolchain archive that OpenWrt itself publishes
for the same release and target. A vendor toolchain with another libc
version works only for images in which **you** build every package.

`CONFIG_MAKE_TOOLCHAIN` packs your own toolchain in the same format.

## 5.6 Using the toolchain by hand

For a quick experiment outside the build system:

```console
$ export STAGING_DIR=$PWD/staging_dir
$ export PATH=$PWD/staging_dir/toolchain-x86_64_gcc-14.3.0_musl/bin:$PATH
$ x86_64-openwrt-linux-musl-gcc -Os -o hello hello.c
```

The compiler warns if `STAGING_DIR` is not set. Programs built this way lack
the hardening flags and dependency tracking. Package anything that you
intend to keep.
