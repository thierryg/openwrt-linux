# 8. Kernel module packages

Kernel modules are packaged like any other software, with one important
difference: a module fits only the kernel it was built with, and the package
manager enforces that.

## 8.1 Modules from the kernel source

Modules that are part of Linux are described in
`package/kernel/linux/modules/*.mk`:

```make
define KernelPackage/leds-gpio
  SUBMENU:=$(LEDS_MENU)
  TITLE:=GPIO LED support
  DEPENDS:= @GPIO_SUPPORT
  KCONFIG:=CONFIG_LEDS_GPIO
  FILES:=$(LINUX_DIR)/drivers/leds/leds-gpio.ko
  AUTOLOAD:=$(call AutoLoad,60,leds-gpio,1)
endef

$(eval $(call KernelPackage,leds-gpio))
```

`KernelPackage` creates a binary package with the prefix `kmod-`, here
`kmod-leds-gpio`.

| Field | Meaning |
| --- | --- |
| `KCONFIG` | kernel options to enable when the package is selected |
| `FILES` | `.ko` files to collect |
| `AUTOLOAD` | how to load the module at boot |
| `MODPARAMS.<module>` | module parameters |

`KCONFIG` entries without a value are set to `m`. An entry such as
`CONFIG_FOO=y` forces a built-in option. **A `=y` entry changes the kernel
image itself**, so selecting the package has an effect even if it is `m` in
the OpenWrt configuration.

`FILES` and `KCONFIG` accept version conditions:
`$(LINUX_DIR)/drivers/foo/foo.ko@ge6.6` applies from kernel 6.6 on.

If a target builds the driver into the kernel, the package is still created.
It prints `NOTICE: module '...' is built-in.` and contains no module, so
dependencies on it keep working.

## 8.2 Out-of-tree modules

The example in [`examples/kmod-hello`](../../examples/kmod-hello/Makefile):

```make
include $(TOPDIR)/rules.mk
include $(INCLUDE_DIR)/kernel.mk

PKG_NAME:=hello-kmod
PKG_RELEASE:=1

include $(INCLUDE_DIR)/package.mk

define KernelPackage/hello
  SUBMENU:=Other modules
  TITLE:=Example out-of-tree module
  FILES:=$(PKG_BUILD_DIR)/hello.ko
  AUTOLOAD:=$(call AutoProbe,hello)
endef

define Build/Compile
	+$(KERNEL_MAKE) $(PKG_JOBS) M="$(PKG_BUILD_DIR)" modules
endef

$(eval $(call KernelPackage,hello))
```

`KERNEL_MAKE` holds the kernel source directory, architecture, cross
prefix, and compiler, so the module is built with the same settings as the
kernel. `kernel.mk` must be included **before** `package.mk`: it moves
`PKG_BUILD_DIR` into the kernel's build directory, which separates builds
for different kernels.

If one out-of-tree module uses symbols of another, declare the dependency
and pass the symbol file. `kernel.mk` collects `Module.symvers` files in
`$(PKG_SYMVERS_DIR)`; the engine copies them for the next module if you list
their directories in `PKG_EXTMOD_SUBDIRS`.

## 8.3 Loading order

| Macro | File on target | When |
| --- | --- | --- |
| `AutoProbe,<modules>` | `/etc/modules.d/<name>` | normal boot, no order |
| `AutoLoad,<nn>,<modules>` | `/etc/modules.d/<nn>-<name>` | normal boot, ordered by number |
| `AutoLoad,<nn>,<modules>,1` | also `/etc/modules-boot.d/` | early, before the root filesystem is mounted |

`kmodloader` reads these directories. Module dependencies are resolved by
the loader; the number matters only for order between unrelated modules.
Storage drivers needed for the overlay must use the early form or be built
into the kernel.

## 8.4 Version binding

This is the dependency that was recorded for the example module:

```yaml
name: kmod-hello
version: 6.12.122-r1
depends: # 1 items
  - kernel=6.12.122~4ccadfe0a10b67abfe7925d582844108-r1
```

The long value is the *vermagic* hash of the kernel configuration. The
package can be installed only if the `kernel` package on the device has
exactly this version. [Section 9.6](09-kernel.md#96-vermagic) explains how
the hash is computed and how to keep it compatible with official builds.

On the running system:

```console
# dmesg | grep hello
[    7.502531] hello: hello, OpenWrt (kernel 6.12.122)
# modinfo hello
filename:	/lib/modules/6.12.122/hello.ko
license:	GPL
depends:	
name:		hello
retpoline:	Y
vermagic:	6.12.122 SMP mod_unload 
parm:		who (charp)
```

The kernel's own `vermagic` string contains no hash. A module that was built
with a different configuration but the same version would pass that check and
could corrupt memory. This is why the package dependency exists, and why
copying `.ko` files between builds with `scp` is dangerous.

## 8.5 Module or built-in?

| Choose built-in (`=y` in the target's kernel configuration) | Choose a `kmod-` package |
| --- | --- |
| needed to mount the root filesystem | needed by some devices of the target only |
| needed for the console, watchdog, or clocks | optional features |
| used by every device of the target | large drivers, such as Wi-Fi |

Every built-in driver costs flash and RAM on all devices of the target. On
devices with a small kernel partition, one additional built-in driver can
make the image exceed its limit.
