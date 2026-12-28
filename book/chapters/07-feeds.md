# 7. Feeds

The main repository contains only what is needed to build and boot a basic
router. Everything else comes from **feeds**: separate repositories with the
same recipe format.

## 7.1 Configuration

`feeds.conf.default` in 25.12.7 pins every feed to a commit:

```text
src-git packages https://git.openwrt.org/feed/packages.git^68f46d5b72031fee03fb43cce1ec09899c4e7dc2
src-git luci https://git.openwrt.org/project/luci.git^4574ce50db23612dffab7edd4ea2c3ac4bdc72c6
src-git routing https://git.openwrt.org/feed/routing.git^bfe1c696846e6c5bf69df97d155f639879cf9729
src-git telephony https://git.openwrt.org/feed/telephony.git^c58ec5a6703966dcccb53d0919698c8aba3a9ef5
src-git video https://github.com/openwrt/video.git^094bf58da6682f895255a35a84349a79dab4bf95
```

If a file named `feeds.conf` exists, it **replaces** the default file.

| Type | Behavior |
| --- | --- |
| `src-git` | shallow clone |
| `src-git-full` | full clone, for work inside the feed |
| `src-link` | symlink to a local directory |
| `src-cpy` | copy of a local directory |
| `src-include` | include another feed list |
| `src-svn`, `src-hg`, `src-bzr`, `src-darcs`, `src-gitsvn` | other version control systems |

| Suffix | Meaning |
| --- | --- |
| `;branch` | follow a branch or tag |
| `^commit` | use exactly this commit |

A feed with `^commit` is not changed by `feeds update`. Use this form for
every product build.

## 7.2 Update and install

```console
$ ./scripts/feeds update -a
$ ./scripts/feeds install -a
```

![Feed update and install](../diagrams/feeds-flow.svg)

`update` clones or pulls each feed into `feeds/<name>` and scans it with the
same dump mechanism as the main tree. The result is `feeds/<name>.index`.

`install` creates symlinks in `package/feeds/<name>/`. Nothing is compiled.
Only installed packages take part in the metadata scan and appear in the
menu. Dependencies are installed too.

| Command | Effect |
| --- | --- |
| `feeds update <name>` | update one feed |
| `feeds update -i` | rebuild the indexes only, after a local change |
| `feeds install <pkg>` | install one package and its dependencies |
| `feeds install -p <feed> <pkg>` | prefer this feed |
| `feeds install -p <feed> -f <pkg>` | override a package of the main tree |
| `feeds uninstall <pkg>` | remove the symlink |
| `feeds list -r <feed>` | list the packages of a feed |
| `feeds search <text>` | search names and descriptions |

Install only what you need instead of `-a`. The scan is faster, and the menu
stays small.

## 7.3 When two feeds have the same package

Without `-p`, the first feed in the file that contains the package wins. If
the package exists in the main tree, the feed copy is ignored unless you use
`-f`. With `-f`, the metadata scan records an override, and the main tree's
recipe is skipped.

To replace an upstream package in a reproducible way, put your feed **first**
in `feeds.conf` and install your packages explicitly:

```console
$ ./scripts/feeds install -p mycompany -f dnsmasq
```

An overridden package no longer receives updates from upstream, including
security fixes. Keep the list short, and compare each recipe with upstream
when you rebase. Often a patch or a UCI default is enough.

## 7.4 A product feed

A feed is a Git repository with package directories at any depth up to five:

```text
mycompany-feed/
├── apps/
│   ├── device-agent/
│   │   ├── Makefile
│   │   └── files/
│   └── provisioning/
├── kernel/
│   └── sensor-driver/
└── meta/
    └── product-defaults/
        ├── Makefile
        └── files/etc/uci-defaults/90-product
```

Three habits pay off:

* Create one **meta package** per product that depends on everything the
  product needs. The seed configuration then has one package line.
* Put UCI defaults in a package and not in the `files/` directory. A package
  has a version, appears in the manifest and SBOM, and can be upgraded.
* During development, use a link; in CI, use a commit:

```text
src-link mycompany /home/dev/mycompany-feed
src-git  mycompany https://git.example.com/mycompany-feed.git^<commit>
```

## 7.5 Feeds in the image

The image contains the list of repositories for its package manager, in
`/etc/apk/repositories.d/distfeeds.list`. It is generated from the feeds of
the build and from `CONFIG_VERSION_REPO`. On a product with its own
packages, point `CONFIG_VERSION_REPO` to your server, or remove the list.
Otherwise the device offers packages from openwrt.org that were not built
with your configuration. Kernel modules from there will refuse to install,
for the reason explained in [section 9.6](09-kernel.md#96-vermagic).

## 7.6 Recording what was used

`./scripts/feeds list -fs` prints the feeds with the commits that are checked
out. The build saves this as `feeds.buildinfo` next to the images. Copy that
file to `feeds.conf` to rebuild with the same sources.
