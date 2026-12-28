# SPDX-License-Identifier: GPL-2.0-only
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
  Minimal daemon used by the OpenWrt build-system book. It publishes a
  "hello" object on ubus, reads /etc/config/hello through its init
  script, and runs under procd as an unprivileged user.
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
