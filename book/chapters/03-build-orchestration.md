# 3. Build orchestration

This chapter explains what happens between typing `make` and seeing the
first compiler run. The files involved are `Makefile`, `include/toplevel.mk`,
`include/subdir.mk`, `include/depends.mk`, and `include/verbose.mk`.

## 3.1 Two passes through one Makefile

The top-level `Makefile` is read twice. The variable `OPENWRT_BUILD`
selects the pass.

```make
ifneq ($(OPENWRT_BUILD),1)
  _SINGLE=export MAKEFLAGS=$(space);

  override OPENWRT_BUILD=1
  export OPENWRT_BUILD
  GREP_OPTIONS=
  export GREP_OPTIONS
  CDPATH=
  export CDPATH
  include $(TOPDIR)/include/debug.mk
  include $(TOPDIR)/include/depends.mk
  include $(TOPDIR)/include/toplevel.mk
else
  include rules.mk
  include $(INCLUDE_DIR)/depends.mk
  include $(INCLUDE_DIR)/subdir.mk
  include target/Makefile
  include package/Makefile
  include tools/Makefile
  include toolchain/Makefile
```

![The two passes of the top-level Makefile](../diagrams/two-pass-make.svg)

**First pass: environment and configuration.** `toplevel.mk` removes
variables that would leak from your shell (`CROSS_COMPILE`, `ARCH`,
`CFLAGS`, `LDFLAGS`, quilt and Perforce settings), computes `REVISION` and
`SOURCE_DATE_EPOCH`, and makes sure `.config` exists. It defines the
configuration targets such as `menuconfig` itself. Everything else falls
into a catch-all rule, shortened here:

```make
%::
	@+$(PREP_MK) $(NO_TRACE_MAKE) -r -s prereq
	@( \
		cp .config tmp/.config; \
		./scripts/config/conf $(KCONF_FLAGS) --defconfig=tmp/.config \
			-w tmp/.config Config.in > /dev/null 2>&1; \
		if ./scripts/kconfig.pl '>' .config tmp/.config | grep -q CONFIG; then \
			printf "WARNING: your configuration is out of sync. ..."; \
		fi \
	)
	@+$(ULIMIT_FIX) $(SUBMAKE) -r $@
```

It checks prerequisites, warns if `.config` no longer matches the menus, and
calls Make again with the same goal.

**Second pass: the real graph.** `rules.mk` can now include `.config`
because the first pass guaranteed that it exists. The four sub-Makefiles add
their directories to a single dependency graph.

The split has a practical consequence. The warning "your configuration is
out of sync" does **not** stop the build. The build continues with the old
file. Run `make defconfig` and look at the difference before you continue.

## 3.2 The top-level sequence

The second pass orders the large steps through stamp files:

```make
$(toolchain/stamp-compile): $(tools/stamp-compile)
$(target/stamp-compile): $(toolchain/stamp-compile) $(tools/stamp-compile) $(BUILD_DIR)/.prepared
$(package/stamp-compile): $(target/stamp-compile) $(package/stamp-cleanup)
$(package/stamp-install): $(package/stamp-compile)
$(target/stamp-install): $(package/stamp-compile) $(package/stamp-install)
```

![Sequence of a complete make world](../diagrams/world-sequence.svg)

`target/compile` runs **before** `package/compile`: the kernel is configured
and its modules are built first, because kernel module packages only collect
the resulting `.ko` files. `target/install` runs **last**: it links the
final kernel image and writes firmware images from the finished root
filesystem.

After the graph completes, `world` runs three more goals in order:
`package/index` writes and signs the repository index,
`json_overview_image_info` writes `profiles.json`, and `checksum` writes
`sha256sums`. The `prepare` goal, which waits for the tools, the toolchain, and
the kernel, writes the three `*.buildinfo` files that let someone else
reproduce the build.

## 3.3 `subdir.mk`: from directories to targets

You can write `make package/dropbear/compile` although no Makefile contains
such a rule. The `subdir` macro generates it. For each directory in
`<dir>/builddirs` and each goal in `DEFAULT_SUBDIR_TARGETS`, it creates a
target named after the path. The goals defined in `rules.mk` include
`clean`, `download`, `prepare`, `compile`, `update`, `refresh`, `prereq`,
`dist`, `distcheck`, `configure`, `check`, and their `host-` variants.

Useful combinations:

| Command | Effect |
| --- | --- |
| `make package/dropbear/compile V=s` | build one package and what it needs |
| `make package/dropbear/{clean,compile} V=s` | build it from scratch |
| `make package/dropbear/check V=s` | check hashes and patches |
| `make tools/squashfs4/compile` | build one host tool |
| `make toolchain/gcc/final/compile` | build one toolchain stage |
| `make target/linux/prepare` | unpack and patch the kernel |
| `make target/linux/clean` | remove the kernel build |

Dependencies between directories are plain Make variables. For packages they
come from `tmp/.packagedeps`, generated from metadata. For host tools they
are written by hand in `tools/Makefile`:

```make
$(curdir)/squashfs4/compile := $(curdir)/xz/compile $(curdir)/zlib/compile
```

## 3.4 Stamps

There are two families of stamps.

**Directory stamps** come from the `stampfile` macro. They cover a whole
stage: `staging_dir/target-*/stamp/.package_compile`, for example. The macro
runs `scripts/timestamp.pl` over the stage's directory. If any file is newer
than the stamp, the stage runs again.

**Package stamps** live in the package build directory. This is the listing
from the `hello-ubus` example:

```console
$ ls -A build_dir/target-x86_64_musl/hello-ubus-1.0.0 | grep '^\.[pcb]'
.prepared_f62f450b0b4fd492b4b42d140d59d8a3_18f1e190c5d53547fed41a3eaa76e9e9
.configured_68b329da9893e34099c7d8ad5cb9c940
.built
```

| Stamp | Suffix | Runs again when |
| --- | --- | --- |
| `.prepared_<a>_<b>` | `a`: hash of the package directory; `b`: hash of selected configuration values | a recipe, patch, or source file changes |
| `.configured_<c>` | `c`: hash of the options in `PKG_CONFIG_DEPENDS` | one of those options changes |
| `.built` | none | a file in the build directory is newer |
| `.<pkg>_installed` (in `staging_dir`) | none | `.built` is newer |

![Package states and the stamps between them](../diagrams/stamps.svg)

The hash in the `.prepared` name works because Make treats a different file
name as a different, missing target. The rule for a missing `.prepared`
starts with `rm -rf $(PKG_BUILD_DIR)`. **Editing anything in the package
directory therefore deletes the build directory**, including work you did
there by hand. [Section 6.10](06-packages.md#610-working-on-package-source)
shows how to work on sources safely.

By default the hash covers file names and modification times (`find_md5`).
With `CONFIG_AUTOREMOVE`, the build uses file contents instead
(`find_md5_reproducible`). A `git checkout` that touches files can thus
trigger rebuilds even when nothing changed.

The second consequence: if a package reads a `CONFIG_*` option in its
Makefile but does not list it in `PKG_CONFIG_DEPENDS`, changing the option
does not rebuild the package. This is a common bug in private packages.

## 3.5 Clean targets

| Target | Removes |
| --- | --- |
| `package/<name>/clean` | one package's build directory and its output |
| `clean` | `build_dir/target-*`, `staging_dir/target-*`, `bin/`, and logs |
| `targetclean` | the above, plus the toolchain |
| `dirclean` | the above, plus host tools and `tmp/` |
| `config-clean` | the Kconfig programs in `scripts/config` |
| `distclean` | the above, plus `.config`, `dl/`, `feeds/`, `logs/`, and local signing keys |

`distclean` deletes `key-build*`. It does not delete `private-key.pem`, the
apk key, but do not depend on that: keep signing keys outside the tree
([chapter 13](13-security.md)).

Use the narrowest target that solves the problem. `clean` is enough after
most configuration changes. `targetclean` is needed after toolchain changes.

## 3.6 Verbosity and logs

`include/verbose.mk` interprets `V`:

| Option | Output |
| --- | --- |
| none | one line per directory |
| `V=1` or `V=w` | adds warnings and errors printed by tools |
| `V=s` or `V=99` | every command and its output |
| `V=sc` | also makes Ninja, kbuild, and U-Boot print full command lines |

`DEBUG` traces the build system itself: `d` shows directories, `t` targets,
`r` rebuild decisions, `v` removes silencing. `DEBUG=r` answers "why is this
rebuilding?".

With `CONFIG_BUILD_LOG=y`, each directory writes its own log under `logs/`.
Always enable it in CI. In a parallel build, the console mixes output from
many packages, while the file `logs/package/network/services/dropbear/compile.txt`
does not.

To find the real error after a failed parallel build:

```console
$ make -j$(nproc) || make -j1 V=s
```

The second command continues from the stamps and fails on the same package
with readable output.

## 3.7 Parallelism

`-j` works across packages through GNU Make's jobserver, which is shared
with the sub-makes. Inside a package, parallel compilation depends on
`PKG_BUILD_PARALLEL`, which passes the jobserver on. Packages that use
CMake or Meson enable it by default because Ninja is used.

`toplevel.mk` declares `.NOTPARALLEL`, so the first pass is always serial.
Steps that write to shared locations use `flock` through the `locked` macro.
One example is copying files into `staging_dir`.

A failure that appears only with `-j` means a missing dependency. Do not
"fix" it with `-j1`. Add the dependency.

## 3.8 A measured build

The full source build used in this book, for the OpenWrt One with its default
packages and a small seed configuration
([section 4.5](04-configuration.md#45-seed-files)):

| Item | Value |
| --- | --- |
| Machine | Intel Core i7-1360P, 16 threads |
| Container limits | 10 CPUs, 9 GB of memory, low priority |
| Command | `make -j12` |

| Step | Time |
| --- | ---: |
| `make defconfig` in a clean tree | 17 s |
| `make download` | 58 s |
| `make -j12`, elapsed | 34 min 25 s |
| `make -j12`, CPU time (user + system) | 4 h 14 min |
| second `make -j12` without changes | 1 min 47 s |
| after `touch package/network/services/dropbear/Makefile` | 1 min 53 s |

The last two rows are single runs in a container with 12 CPUs. A build
without changes is not free: Make enters every package directory to check
its stamps, and `target/install` creates the images again.

| Directory | Size |
| --- | ---: |
| `dl/` | 1.2 GB |
| `build_dir/` | 14 GB |
| `staging_dir/` | 0.9 GB |
| `bin/` | 84 MB |

The build ends with these goals, which match the sequence in section 3.2:

```text
 make[2] package/install
 make[2] target/install
 make[3] -C target/linux install
 make[2] package/index
 make[2] json_overview_image_info
 make[2] checksum
```

The compiler is built twice, and host tools such as CMake are large. For a
minimal configuration, tools and toolchain are a large part of the total
time. That part is the same for every image of the architecture, which is
why CI systems cache it ([section 15.3](15-ci-cd.md#153-caches)).
