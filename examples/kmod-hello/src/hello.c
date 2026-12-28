// SPDX-License-Identifier: GPL-2.0-only
#define pr_fmt(fmt) KBUILD_MODNAME ": " fmt

#include <linux/module.h>
#include <linux/utsname.h>

static char *who = "OpenWrt";
module_param(who, charp, 0444);
MODULE_PARM_DESC(who, "Name to greet");

static int __init hello_init(void)
{
	pr_info("hello, %s (kernel %s)\n", who, utsname()->release);
	return 0;
}

static void __exit hello_exit(void)
{
	pr_info("goodbye\n");
}

module_init(hello_init);
module_exit(hello_exit);
MODULE_LICENSE("GPL");
MODULE_DESCRIPTION("Example out-of-tree module");
