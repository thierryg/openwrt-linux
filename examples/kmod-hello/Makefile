# SPDX-License-Identifier: GPL-2.0-only
include $(TOPDIR)/rules.mk
include $(INCLUDE_DIR)/kernel.mk

PKG_NAME:=hello-kmod
PKG_RELEASE:=1

PKG_LICENSE:=GPL-2.0-only

include $(INCLUDE_DIR)/package.mk

define KernelPackage/hello
  SUBMENU:=Other modules
  TITLE:=Example out-of-tree module
  FILES:=$(PKG_BUILD_DIR)/hello.ko
  AUTOLOAD:=$(call AutoProbe,hello)
endef

define KernelPackage/hello/description
  Out-of-tree module used by the OpenWrt build-system book.
endef

define Build/Compile
	+$(KERNEL_MAKE) $(PKG_JOBS) M="$(PKG_BUILD_DIR)" modules
endef

$(eval $(call KernelPackage,hello))
