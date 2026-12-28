# 14. Reproducible builds and SBOM

A build is **reproducible** if the same source, configuration, and tools
give bit-identical output on any machine, at any time. This allows you to
prove that a binary comes from a given source, to rebuild an old release for
a fix, and to share build caches safely.

## 14.1 Sources of differences

| Source | Countermeasure in OpenWrt |
| --- | --- |
| Time of build | `SOURCE_DATE_EPOCH`, taken from `version.date` or the last Git commit |
| Build path | `-fmacro-prefix-map`, or `-ffile-prefix-map` with `CONFIG_REPRODUCIBLE_DEBUG_INFO` |
| Host tools | most tools are built from source |
| File order and ownership | sorted lists, owner 0, fixed timestamps |
| Kernel build user and host | `CONFIG_KERNEL_BUILD_USER`, `CONFIG_KERNEL_BUILD_DOMAIN` |
| Changing sources | hashes for archives, commits for feeds |
| Locale and time zone | `LC_ALL=C`, `TZ=UTC` in the top-level Makefile |

## 14.2 An experiment

The same image was built twice with two separate ImageBuilder directories.
The SquashFS images were identical, byte for byte.

The kernel in the image was also identical to the one in the official
release. A comparison of the root filesystem with the official one showed
three kinds of differences:

* The package selection was different, as expected.
* `busybox` had the same size and code but another embedded time stamp:
  2026-12-19 16:48:45 in the official image, and 2026-12-23 22:57:59 in the
  package repository. The package had been rebuilt from a later commit of
  the stable branch, and `SOURCE_DATE_EPOCH` follows the commit.
* `libnftables.so` had the same size and different content. The cause was
  not investigated.

The second point is instructive. A reproducible build does not mean that a
repository never changes. **Pin the packages, not only the recipe.**

## 14.3 What to pin

| Input | How |
| --- | --- |
| Main tree | commit hash, not a branch |
| Feeds | `^commit` in `feeds.conf` |
| Configuration | seed file in Git |
| Source archives | your own mirror of `dl/`; hashes are already in the recipes |
| Build environment | container image, referenced by digest |
| ImageBuilder packages | your own copy of the repository |
| Keys | outside the tree; the public key is part of the image |

Archives disappear from the internet. A mirror of `dl/` is the most
important item for a product that must be maintained for ten years.

## 14.4 Checking your build

Build twice under conditions that differ on purpose: another directory,
another user, another number of jobs, another day.

```console
$ (cd a/bin && find . -type f -exec sha256sum {} +) | sort -k2 > a.sums
$ (cd b/bin && find . -type f -exec sha256sum {} +) | sort -k2 > b.sums
$ diff a.sums b.sums
$ diffoscope a/bin/.../foo.apk b/bin/.../foo.apk
```

`diffoscope` unpacks archives recursively and shows the first real
difference. Common findings in own packages are `__DATE__`, a Git version
with `-dirty`, unsorted `glob()` results in Python generators, and random
identifiers.

Signatures contain random data. Compare files before they are signed;
`profiles.json` has the field `sha256_unsigned` for this purpose.

## 14.5 Software bill of materials

With `CONFIG_JSON_CYCLONEDX_SBOM=y` (default in official builds), the build
writes CycloneDX 1.4 files: one per image and one per package repository.

```json
{
  "type": "application",
  "name": "dropbear",
  "version": "2026.95",
  "cpe": "cpe:/a:dropbear_ssh_project:dropbear_ssh:2026.95",
  "licenses": [{ "license": { "name": "MIT" } }]
}
```

![From recipe metadata to vulnerability report](../diagrams/sbom-flow.svg)

The data comes from `PKG_LICENSE`, `PKG_CPE_ID`, and the version in the
recipe. The quality of the SBOM is therefore the quality of the recipes. In
the lab image, 88 of 138 components had a CPE identifier. A scanner that
matches only by CPE does not see the other 50.

> **The ImageBuilder's SBOM can be incomplete.** The lab image contained 140
> packages, but its SBOM listed 138 components. The two missing ones were
> `hello-ubus` and `kmod-hello`, the locally added packages. The generator
> skips packages that are not in the ImageBuilder's own metadata, without a
> warning. Always compare the SBOM with the `.manifest`.

The names also differ: the manifest lists `libubox20260213`, and the SBOM
lists `libubox`. A comparison script has to remove the ABI suffix.

Other limits:

* Patches are not recorded. A CVE that was fixed by a patch in the recipe
  still appears as open. Record such decisions in a VEX document.
* Statically linked or bundled code inside a package is not visible.
* Host tools and the toolchain are not listed.
* The `timestamp` in the file is the time of generation, so the SBOM file
  itself is not bit-identical between builds.

## 14.6 License compliance

`make package/<name>/{clean,prepare}` shows exactly the patched source that
was built. For a release, archive the following:

* the main tree and feeds at the used commits, with your changes;
* the contents of `dl/`;
* the configuration, manifest, and SBOM.

This covers most of the "complete corresponding source" of GPL components,
including the build scripts. Whether it is sufficient in your case is a
question for a lawyer.
