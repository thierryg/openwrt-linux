# 6. Packages

This is the chapter to read twice. Almost every product task ends in a
package recipe: a new application, a patched library, a kernel module, a
configuration change.

## 6.1 Anatomy of a recipe

The complete recipe of the example daemon in
[`examples/hello-ubus`](../../examples/hello-ubus/Makefile):

```make
include $(TOPDIR)/rules.mk

PKG_NAME:=hello-ubus
PKG_VERSION:=1.0.0
PKG_RELEASE:=1

PKG_LICENSE:=GPL-2.0-only
PKG_MAINTAINER:=Example Maintainer <maintainer@example.com>

# "Regular" PIE mode is opt-in: ask for a position-independent executable.
PKG_ASLR_PIE_REGULAR:=1
PKG_BUILD_FLAGS:=gc-sections

include $(INCLUDE_DIR)/package.mk
include $(INCLUDE_DIR)/cmake.mk

define Package/hello-ubus
  SECTION:=utils
  CATEGORY:=Utilities
  TITLE:=Example ubus daemon supervised by procd
  DEPENDS:=+libubox +libubus +libblobmsg-json
  USERID:=hello=877:hello=877
endef

define Package/hello-ubus/description
  Minimal daemon used by the OpenWrt build-system book. ...
endef

define Package/hello-ubus/conffiles
/etc/config/hello
endef

define Package/hello-ubus/install
	$(INSTALL_DIR) $(1)/usr/sbin $(1)/etc/init.d $(1)/etc/config
	$(INSTALL_DIR) $(1)/usr/share/acl.d
	$(INSTALL_BIN) $(PKG_INSTALL_DIR)/usr/sbin/hello-ubus $(1)/usr/sbin/
	$(INSTALL_BIN) ./files/hello.init $(1)/etc/init.d/hello
	$(INSTALL_CONF) ./files/hello.config $(1)/etc/config/hello
	$(INSTALL_DATA) ./files/hello_acl.json $(1)/usr/share/acl.d/
endef

$(eval $(call BuildPackage,hello-ubus))
```

The order is significant:

1. `rules.mk` defines global variables.
2. `PKG_*` variables describe the source. They must be set **before**
   `package.mk`, which computes directories and stamp names from them.
3. `package.mk` provides the engine. `cmake.mk` then overrides the default
   configure, compile, and install steps.
4. `define` blocks describe the binary package. They are stored, not run.
5. `BuildPackage` turns everything into Make rules. It must come last.

Two traps cause most syntax errors. Recipe lines inside `install` need a
**tab**. In blocks that are evaluated by `eval`, `$` must be doubled when
the shell should see it: write `$$file`.

## 6.2 Where the source comes from

| Case | Variables |
| --- | --- |
| Release archive | `PKG_SOURCE`, `PKG_SOURCE_URL`, `PKG_HASH` |
| Git commit | `PKG_SOURCE_PROTO:=git`, `PKG_SOURCE_URL`, `PKG_SOURCE_VERSION`, `PKG_SOURCE_DATE`, `PKG_MIRROR_HASH` |
| In the recipe | a `src/` directory, which is copied automatically |

`hello-ubus` uses the third form. For code that you maintain, prefer a
separate Git repository and the second form: the recipe then records an
exact commit.

![How a source archive is obtained and verified](../diagrams/download-sequence.svg)

`scripts/download.pl` handles archives:

* It expands short names such as `@GNU`, `@KERNEL`, `@SF`, and `@DEBIAN`
  from `scripts/projectsmirrors.json`.
* It tries your own mirrors first, from the optional file
  `scripts/localmirrors`, `CONFIG_LOCALMIRROR`, and `DOWNLOAD_MIRROR`, then `PKG_SOURCE_URL`, then OpenWrt's own source
  mirrors.
* It computes the SHA-256 while downloading and deletes a file that does
  not match.

For Git sources, the build first tries to download a ready-made archive with
the name `<name>-<version>.tar.zst` from the mirrors and verifies it against
`PKG_MIRROR_HASH`. Only if that fails does it clone the repository and pack
an archive itself, with sorted names, fixed owners, and the commit time as
timestamp. The archive is therefore the same everywhere, and one hash covers
both ways.

`PKG_HASH:=skip` disables verification. It is acceptable while you are
developing, and never in a commit.

To fill in or check hashes:

```console
$ make package/foo/download V=s
$ make package/foo/check V=s               # report
$ make package/foo/check V=s FIXUP=1       # write the correct hash
```

`FIXUP=1` records whatever was downloaded. Compare the result with the hash
or signature that the upstream project publishes before you commit it.

## 6.3 The build pipeline

![Sequence of make package/hello-ubus/compile](../diagrams/package-sequence.svg)

| Step | Default action | Override | Hooks |
| --- | --- | --- | --- |
| download | fetch and verify | `define Download/<name>` for extra files | `Hooks/Download` |
| prepare | unpack, copy `src/`, apply `patches/` | `Build/Prepare` | `Hooks/Prepare/Pre`, `Post` |
| configure | `./configure` with cross arguments | `Build/Configure` | `Hooks/Configure/Pre`, `Post` |
| compile | `make` | `Build/Compile` | `Hooks/Compile/Pre`, `Post` |
| install | `make install` into `$(PKG_INSTALL_DIR)`, if `PKG_INSTALL:=1` | `Build/Install` | `Hooks/Install/Post` |
| stage | copy headers and libraries to `staging_dir` | `Build/InstallDev` | `Hooks/InstallDev/Pre`, `Post` |
| package | copy files, strip, check libraries, create `.apk` | `Package/<name>/install` | none |

Override a step and call its default when you only need to add something:

```make
define Build/Prepare
	$(call Build/Prepare/Default)
	$(SED) 's,/usr/local,/usr,g' $(PKG_BUILD_DIR)/config.h
endef
```

### Build system helpers

| Include | For | Main variables |
| --- | --- | --- |
| none | autotools and plain Make | `CONFIGURE_ARGS`, `CONFIGURE_VARS`, `MAKE_FLAGS` |
| `cmake.mk` | CMake (uses Ninja) | `CMAKE_OPTIONS`, `CMAKE_SOURCE_SUBDIR` |
| `meson.mk` | Meson | `MESON_ARGS` |
| `kernel.mk` | kernel modules | `KERNEL_MAKE`, `LINUX_DIR` |
| `nls.mk` | gettext and iconv | `INTL_DEPENDS`, `ICONV_DEPENDS` |

For autotools projects, `PKG_FIXUP:=autoreconf` regenerates `configure`,
which is needed when a patch changes `configure.ac`. `PKG_REMOVE_FILES` can
delete generated files first.

## 6.4 Fields of `Package/<name>`

| Field | Meaning |
| --- | --- |
| `SECTION`, `CATEGORY`, `SUBMENU` | place in the repository and in the menu |
| `TITLE`, `URL` | short description, home page |
| `DEPENDS` | dependencies, see [section 4.3](04-configuration.md#43-dependencies-in-menus) |
| `EXTRA_DEPENDS` | runtime dependency with a version constraint; not used for build order |
| `PROVIDES` | virtual names, for example `@wget-any` |
| `CONFLICTS` | packages that cannot be installed together |
| `VARIANT`, `DEFAULT_VARIANT` | several builds from one source |
| `ABI_VERSION` | appended to the package name of a library |
| `USERID` | user and group to create: `name=uid:group=gid` |
| `ALTERNATIVES` | `priority:link:target` for shared command names |
| `PKGARCH` | `all` for packages without compiled code |
| `HIDDEN`, `BUILDONLY` | keep out of the menu; no package file |

Set `PKGARCH:=all` only when no file depends on the architecture.

### Build dependencies

`DEPENDS` also orders the build: `hello-ubus` needs `libubus`, so
`package/system/ubus` is compiled first. Use `PKG_BUILD_DEPENDS` for
something needed only at build time, such as a header-only library or a host
program (`PKG_BUILD_DEPENDS:=python3/host`).

## 6.5 Library packages and `InstallDev`

A library has to be visible to other packages at build time:

```make
define Build/InstallDev
	$(INSTALL_DIR) $(1)/usr/include $(1)/usr/lib/pkgconfig
	$(CP) $(PKG_INSTALL_DIR)/usr/include/* $(1)/usr/include/
	$(CP) $(PKG_INSTALL_DIR)/usr/lib/libfoo.{so*,a} $(1)/usr/lib/
	$(CP) $(PKG_INSTALL_DIR)/usr/lib/pkgconfig/foo.pc $(1)/usr/lib/pkgconfig/
endef
```

`$(1)` is a temporary directory. The engine records the file list in
`staging_dir/target-*/packages/<name>.list` and copies the content into the
sysroot. On the next build it removes the old files by this list.

### ABI versions

When a library changes its binary interface, programs built against the old
one crash. OpenWrt puts the ABI version in the package name. These are the
dependencies recorded in the example package:

```yaml
depends: # 4 items
  - libblobmsg-json20260213
  - libc
  - libubox20260213
  - libubus20251202
```

The recipe says `+libubox`; the packager appended the current
`ABI_VERSION`. An update to an incompatible `libubox` cannot silently break
the program, because the package manager will not find the old name.

Change `ABI_VERSION` in your own library whenever you break the ABI.

## 6.6 The library check

After installing the files of a package, the engine lists the shared
libraries that its binaries need and compares them with the libraries
provided by its dependencies. A missing entry stops the build:

```text
Package hello-ubus is missing dependencies for the following libraries:
libubox.so.20260213
```

Add the package that provides the library to `DEPENDS`. The check covers
libraries that are linked and kernel module dependencies. It cannot see a
library loaded with `dlopen()` or a program started from a script.

## 6.7 What is inside the package

apk packages use the ADB container format. The host `apk` can print it:

```console
$ staging_dir/host/bin/apk adbdump --allow-untrusted hello-ubus-1.0.0-r1.apk
info:
  name: hello-ubus
  version: 1.0.0-r1
  arch: x86_64
  license: GPL-2.0-only
  origin: feeds/base/hello-ubus
  ...
  provides: # 1 items
    - hello-ubus-any
```

The engine adds its own files under `lib/apk/packages/`:

| File | Content |
| --- | --- |
| `<name>.list` | installed files |
| `<name>.conffiles` | configuration files |
| `<name>.conffiles_static` | the same, with SHA-256 of the original content |
| `<name>.rusers` | users and groups to create |
| `<name>.alternatives` | alternatives entries |

It also adds scripts. Your `Package/<name>/postinst` runs inside a wrapper
that calls `default_postinst` from `/lib/functions.sh`. That function
creates the users, runs `/etc/uci-defaults` scripts, and enables and starts
init scripts when the package is installed on a live system.

`postinst` also runs **on the build host** while the image is created. In
that case `IPKG_INSTROOT` is set to the root filesystem path. A script that
acts on the running system has to leave early:

```make
define Package/foo/postinst
#!/bin/sh
[ -n "$${IPKG_INSTROOT}" ] && exit 0
/etc/init.d/foo restart
endef
```

## 6.8 Variants: several packages from one source

To build the same source with different options, set `VARIANT` in each
package and test `BUILD_VARIANT` in the build steps:

```make
define Package/foo/Default
  SECTION:=net
  CATEGORY:=Network
  TITLE:=Foo client
endef

define Package/foo-mbedtls
  $(Package/foo/Default)
  TITLE+= (mbedTLS)
  DEPENDS:=+libmbedtls
  PROVIDES:=foo
  VARIANT:=mbedtls
  DEFAULT_VARIANT:=1
endef

define Package/foo-openssl
  $(Package/foo/Default)
  TITLE+= (OpenSSL)
  DEPENDS:=+libopenssl
  PROVIDES:=foo
  VARIANT:=openssl
endef

ifeq ($(BUILD_VARIANT),openssl)
  CMAKE_OPTIONS += -DUSE_OPENSSL=ON
endif

$(eval $(call BuildPackage,foo-mbedtls))
$(eval $(call BuildPackage,foo-openssl))
```

Each variant has its own build directory. Without `VARIANT`, several
`BuildPackage` calls share one build, which is the right choice for
splitting a program and its library into two packages.

## 6.9 Configuration files and services

A package that behaves well on OpenWrt has four more parts. All are in the
example.

**UCI configuration.** `/etc/config/hello` is listed in `conffiles`, so
package upgrades and `sysupgrade` keep the user's changes. Install it with
`INSTALL_CONF` (mode 0600).

**A procd init script.** The service describes what to run, and procd
supervises it:

```sh
start_service() {
	local enabled greeting

	config_load hello
	config_get_bool enabled main enabled 1
	config_get greeting main greeting hello
	[ "$enabled" -eq 1 ] || return 0

	procd_open_instance
	procd_set_param command /usr/sbin/hello-ubus -g "$greeting"
	procd_set_param user hello
	procd_set_param group hello
	procd_set_param no_new_privs 1
	procd_set_param respawn
	procd_set_param stderr 1
	procd_close_instance
}

service_triggers() {
	procd_add_reload_trigger hello
}
```

The daemon runs in the foreground. A daemon that forks into the background
is lost to procd.

**A dedicated user.** `USERID` creates it. Choose a fixed number that is not
used elsewhere, so that file ownership survives reinstallation.

**An ACL.** A process that is not root may only talk to ubus as far as a
file in `/usr/share/acl.d` allows.

**First-boot scripts.** Files in `/etc/uci-defaults/` run once, in name
order, and are deleted if they exit with 0. A script that fails stays and
runs again at every boot.

> **These scripts also run after every `sysupgrade`.** The new root
> filesystem contains them again. During the tests for this book, a script
> that set a value unconditionally replaced the user's setting after an
> upgrade. Change a value only if it still has the default:
>
> ```sh
> [ "$(uci -q get hello.main.greeting)" = "hello" ] &&
> 	uci set hello.main.greeting='bonjour'
> ```

The running service in QEMU:

```console
# ubus -v list hello
'hello' @81e83afc
	"greet":{"name":"String"}
	"status":{}
# ubus call hello greet '{"name":"engineer"}'
{
	"message": "bonjour, engineer",
	"calls": 1
}
# ubus call hello status
{
	"greeting": "bonjour",
	"calls": 1,
	"uid": 877
}
```

## 6.10 Working on package source

Changing files in `build_dir` is risky because the next change to the recipe
deletes them. Choose one of these methods.

**Quilt, to maintain patches.**

```console
$ make package/foo/{clean,prepare} V=s QUILT=1
$ cd build_dir/target-*/foo-1.2
$ quilt push -a                    # apply existing patches
$ quilt new 010-fix-crash.patch
$ quilt edit src/main.c
$ quilt refresh
$ cd -
$ make package/foo/update V=s      # copy patches back to the recipe
```

`make package/foo/refresh` applies the patches and rewrites them without
offsets or fuzz. Run it after every version bump.

**A Git checkout.** If `git-src/<PKG_NAME>/.git` exists at the top of the
tree, the build checks out that repository instead of downloading. A
`git-src` link inside the package directory does the same when
`CONFIG_SRC_TREE_OVERRIDE` is set. The build uses **committed** content.

**A plain directory.** `USE_SOURCE_DIR` builds a directory in place:

```console
$ make package/foo/{clean,compile} USE_SOURCE_DIR=$HOME/src/foo V=s
```

In all three cases automatic rebuilds are off, because the engine sets
`QUILT`. Return to the normal mode with `make package/foo/clean`.

## 6.11 Review checklist

* `PKG_HASH` or `PKG_MIRROR_HASH` is set and matches upstream.
* `PKG_LICENSE` uses an SPDX identifier, and `PKG_CPE_ID` is set if one exists.
* `PKG_RELEASE` increases with every change to the recipe and returns to 1
  with a new version.
* Every `CONFIG_*` used in the recipe appears in `PKG_CONFIG_DEPENDS`.
* The build uses `TARGET_CFLAGS` and `TARGET_LDFLAGS`.
* `make package/foo/{clean,compile} -j$(nproc)` works in a clean tree.
* No path of the build host appears in the installed files.
* The service runs without root, or the reason is documented.
