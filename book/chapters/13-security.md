# 13. Security

This chapter covers what the **build system** contributes to security. It
does not replace a threat model for your product.

## 13.1 Compiler hardening

The options are in *Global build settings*, and `include/hardening.mk`
translates them to flags. Defaults in 25.12.7:

| Protection | Symbol | Default | Opt-out in a recipe |
| --- | --- | --- | --- |
| Format string check | `PKG_CHECK_FORMAT_SECURITY` | on | `PKG_CHECK_FORMAT_SECURITY:=0` |
| Position-independent programs | `PKG_ASLR_PIE_REGULAR` | only packages that ask for it | `PKG_ASLR_PIE:=0` |
| Stack protector | `PKG_CC_STACKPROTECTOR_REGULAR` | on | `PKG_SSP:=0` |
| Checked libc functions | `PKG_FORTIFY_SOURCE_1` | level 1 | `PKG_FORTIFY_SOURCE:=0` |
| Read-only relocations | `PKG_RELRO_FULL` | full | `PKG_RELRO:=0` |
| Kernel stack protector | `KERNEL_CC_STACKPROTECTOR_REGULAR` | on | none |

**PIE is opt-in.** In the default "regular" mode, only packages with
`PKG_ASLR_PIE_REGULAR:=1` in the recipe are built as position-independent
programs. A count of the ELF files in the x86/64 lab image, which uses
official packages:

| Type | Files | Full RELRO | Position-independent |
| --- | ---: | ---: | --- |
| Programs with PIE | 13 | 13 | yes |
| Programs without PIE | 29 | 29 | no |
| Libraries | 38 | 38 | yes |

`dropbear` and `procd` are PIE; `busybox` and `netifd` are not. The code of a
non-PIE program is always at the same address, which makes exploits easier.
For a product with enough flash, select these stronger values:

```text
CONFIG_PKG_ASLR_PIE_ALL=y
CONFIG_PKG_CC_STACKPROTECTOR_STRONG=y
CONFIG_PKG_FORTIFY_SOURCE_2=y
```

They change all packages, so you need a full source build and your own
repository.

Check the result in the binary, not in the configuration:

```console
$ readelf -hldW usr/sbin/hello-ubus | grep -E 'Type:|GNU_STACK|GNU_RELRO|FLAGS_1'
  Type:                              DYN (Position-Independent Executable file)
  GNU_STACK      0x000000 0x0000000000000000 ... RW  0x10
  GNU_RELRO      0x002c50 0x0000000000003c50 ... R   0x1
 0x000000006ffffffb (FLAGS_1)            Flags: NOW PIE
```

`GNU_STACK` must not contain `E`, `GNU_RELRO` together with `NOW` means full
RELRO, and `DYN` with `PIE` means a position-independent program.

## 13.2 Privileges of services

OpenWrt services often run as root. procd offers better options, and each
one is a line in the init script:

| Setting | Effect |
| --- | --- |
| `procd_set_param user`, `group` | run without root |
| `procd_set_param no_new_privs 1` | setuid programs have no effect |
| `procd_set_param capabilities <file>` | keep only the listed capabilities |
| `procd_set_param seccomp <file>` | allow only the listed system calls |
| `procd_add_jail <name> [ubus] [log] ...` | separate mount namespace |
| `procd_add_jail_mount <paths>` | read-only paths visible in the jail |
| `procd_add_jail_mount_rw <paths>` | writable paths |

`dnsmasq`, `umdns`, `wpad`, and the NTP client use a jail in the base
system. The NTP client is a good template: it needs a low port and the right
to set the clock, and nothing else.

```sh
[ -x /sbin/ujail -a -e /etc/capabilities/ntpd.json ] && {
	procd_add_jail ntpd ubus
	procd_add_jail_mount "$HOTPLUG_SCRIPT"
	...
	procd_set_param capabilities /etc/capabilities/ntpd.json
	procd_set_param user ntp
	procd_set_param group ntp
	procd_set_param no_new_privs 1
}
```

The condition is a compromise for small devices: without `ujail`, the service
runs unprotected. For a product, make `procd-ujail` a dependency of your
package and remove the condition.

`seccomp-trace` runs a program, records its system calls, and writes a first
version of the filter file. Cover error paths too; a filter that is too
strict kills the service in rare situations.

## 13.3 Mandatory access control

`CONFIG_SELINUX=y` enables SELinux in the kernel, BusyBox, and procd, and
labels the SquashFS image during the build. It needs about 0.5 MiB more
flash. Two policies are available: `refpolicy` in "targeted" form, and the
smaller `dssp` policy written for OpenWrt.

Start in permissive mode, collect denials, extend the policy, and then
enforce it. SELinux is off in official images, and few packages come with
rules. Plan time for it.

## 13.4 Attack surface

Things to decide for each product:

* **Root password.** A default image has none, and SSH accepts the login
  from the LAN. Set a unique password or key per device during production.
* **Serial console.** `/etc/inittab` starts a shell without a password. Set
  `system.@system[0].ttylogin='1'` to require one.
* **Failsafe mode** gives a root shell to anyone with physical access.
  `CONFIG_TARGET_PREINIT_DISABLE_FAILSAFE` removes it.
* **Boot loader console.** It allows arbitrary code before the kernel starts.
* **Packages.** Remove debugging tools, compilers, and unused network services
  from production images.
* **Package repository.** Decide whether devices in the field may install
  packages at all.

## 13.5 Signatures and the chain of trust

![Chain of trust from boot ROM to package](../diagrams/chain-of-trust.svg)

| Object | Mechanism | Default state |
| --- | --- | --- |
| Source archives | SHA-256 in the recipe | enforced |
| Package repository index | ECDSA P-256 signature, key in `/etc/apk/keys/` | enforced |
| Firmware image | `usign` signature with `ucert` certificate | optional, not enforced |
| Boot loader, kernel | SoC secure boot, FIT signature | not configured |
| Root filesystem | dm-verity or FIT hash | not configured |

**Repository.** At the first build, the build system creates `private-key.pem`
and `public-key.pem` in the top directory. The public key is installed in the
image, unless `CONFIG_BUILDBOT` is set, and the private key signs the index.
The index contains the hashes of the packages, so the individual packages
are covered.

> The key pair is created **without asking**, in the source directory. Back
> up the key of your product, and never put it in the repository or in a
> container image. If it is lost, devices in the field cannot accept a new
> repository.

**Firmware images.** With apk-based builds, no image signing key is created,
so images are not signed. To use image signatures:

1. create the `usign` key and the certificate as `key-build`,
   `key-build.pub`, and `key-build.ucert`;
2. install `ucert` and the public key in the image;
3. set `REQUIRE_IMAGE_SIGNATURE=1` for `sysupgrade`.

An administrator can still use `sysupgrade -F`. The check protects against
wrong or modified files, not against an attacker who is already root.

**Boot chain.** Only verification that starts in the boot ROM protects
against changed flash content. The parts are:

1. a public key hash in the fuses of the SoC, and a signed first stage;
2. a first stage that verifies BL31 and U-Boot (Trusted Board Boot);
3. U-Boot with a public key in its control device tree, which accepts only
   signed FIT configurations;
4. a root filesystem inside the signed FIT image, or dm-verity with the root
   hash in the signed part;
5. a writable overlay that cannot replace system files.

OpenWrt contains building blocks for steps 2 to 4 but no ready
configuration. Step 5 conflicts with OpenWrt's overlay design: a file in
`/overlay/upper` hides the verified file in `/rom`. A product with verified
boot has to restrict what the overlay may contain, or mount it only on data
directories.

Fuses are permanent. Test the complete chain with unfused boards first, and
prepare a procedure for key replacement.

## 13.6 Maintenance

The most important security feature is the ability to update.

* Follow the stable branch, and rebase regularly instead of collecting patches.
* Compare the SBOM of each release with vulnerability databases, see
  [chapter 14](14-reproducibility-and-sbom.md#145-software-bill-of-materials).
* Plan the move to the next major release before the support for yours ends.
* Test the update path as carefully as the product features.
