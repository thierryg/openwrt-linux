# 15. Continuous integration

## 15.1 What to build, and when

A full build takes from about half an hour to several hours. Running it for
each commit is rarely useful. Use levels:

| Level | Trigger | Content | Typical time |
| --- | --- | --- | --- |
| 1 | each push | formatting, `shellcheck`, unit tests on the host | seconds |
| 2 | merge request | build changed packages with the SDK | minutes |
| 3 | merge request | ImageBuilder image, boot test in QEMU | minutes |
| 4 | nightly | full build from source, all devices | hours |
| 5 | tag | level 4, plus signing, SBOM check, hardware tests | hours |

![CI pipeline for a product feed](../diagrams/ci-pipeline.svg)

OpenWrt itself uses the same idea. The workflows in `.github/workflows/`
build tools, toolchain, kernel, and packages separately, depending on the
changed paths.

## 15.2 A GitLab pipeline

This pipeline builds a feed with the SDK and tests an image. Adjust the
names and pin the container by digest.

```yaml
variables:
  OPENWRT_VERSION: "25.12.7"
  TARGET: "x86/64"
  BASE_URL: "https://downloads.openwrt.org/releases/${OPENWRT_VERSION}/targets/${TARGET}"
  SDK: "openwrt-sdk-${OPENWRT_VERSION}-x86-64_gcc-14.3.0_musl.Linux-x86_64"
  IB: "openwrt-imagebuilder-${OPENWRT_VERSION}-x86-64.Linux-x86_64"

stages: [package, image, test]

default:
  image: registry.example.com/openwrt-build@sha256:<digest>

package:
  stage: package
  cache:
    key: "sdk-dl"
    paths: [dl/]
  script:
    - curl -fsSLO "${BASE_URL}/${SDK}.tar.zst"
    - curl -fsSL "${BASE_URL}/sha256sums" | grep -F "${SDK}.tar.zst" | sha256sum -c -
    - tar --zstd -xf "${SDK}.tar.zst"
    - mkdir -p dl && rm -rf "${SDK}/dl" && ln -s "$PWD/dl" "${SDK}/dl"
    - cd "${SDK}"
    - cp feeds.conf.default feeds.conf
    - echo "src-link product ${CI_PROJECT_DIR}/feed" >> feeds.conf
    - ./scripts/feeds update base product
    - ./scripts/feeds install -a -p product
    - make defconfig
    - make package/hello-ubus/compile V=s -j"$(nproc)" BUILD_LOG=1
    - cp -r bin/packages ../packages
  artifacts:
    paths: [packages/]
    when: on_success

image:
  stage: image
  script:
    - curl -fsSLO "${BASE_URL}/${IB}.tar.zst"
    - curl -fsSL "${BASE_URL}/sha256sums" | grep -F "${IB}.tar.zst" | sha256sum -c -
    - tar --zstd -xf "${IB}.tar.zst"
    - find packages -name '*.apk' -path '*/product/*' -exec cp {} "${IB}/packages/" ';'
    - make -C "${IB}" image PROFILE=generic PACKAGES="hello-ubus" BIN_DIR="$PWD/out"
    - test -s out/*-squashfs-combined.img.gz
  artifacts:
    paths: [out/]

boot-test:
  stage: test
  tags: [kvm]
  script:
    - examples/qemu-boot-test.py out/*-squashfs-combined.img.gz
        -c 'ubus call hello status'
        -c 'test -z "$(ls /etc/uci-defaults)"'
```

The individual steps (SDK build, ImageBuilder, boot test) were run for this
book on a local machine. The YAML file itself was not run on a GitLab
server.

Checking `sha256sums` over HTTPS protects against broken downloads. To
protect against a compromised server, also verify the signature
`sha256sums.asc` or `sha256sums.sig` with the release key, or store the
expected hash in your repository.

## 15.3 Caches

| Cache | Key | Safe? |
| --- | --- | --- |
| `dl/` | none needed | yes; hashes are verified |
| `ccache` | per target and compiler | yes, if only trusted branches can write |
| `staging_dir/host`, toolchain | commit of `tools/` and `toolchain/`, container digest | yes, with an exact key |
| `build_dir/` | none | no; use a clean directory for releases |

`scripts/ext-tools.sh` installs a prebuilt archive of host tools, and
`scripts/ext-toolchain.sh` a toolchain. The upstream workflows use both.

`CONFIG_CCACHE=y` helps repeated builds of the same package after a clean.
It does not help when the compiler itself changes. Release builds should run
without a shared cache.

`scripts/dl_cleanup.py` removes old versions from a `dl/` cache.

## 15.4 Build machines

* Compilation is limited by CPU, unpacking and staging by storage. Use local
  NVMe drives, not network filesystems.
* Plan 1 GB to 2 GB of memory per job for C++ packages.
* Do not run as root. The configure scripts of some tools refuse it, and a faulty
  recipe could overwrite files of the host.
* `CONFIG_AUTOREMOVE=y` deletes build directories after packaging and keeps
  disk use low.
* `make -j$(nproc) || make -j1 V=s` is common but hides race conditions in
  recipes. Use `CONFIG_BUILD_LOG=y`, and publish `logs/` when a job fails.

## 15.5 Signing and release

Compilation runs code from many projects. The machine that does it should
not hold release keys.

![Separation of build and signing](../diagrams/signing-sequence.svg)

1. The build job creates unsigned images and a list of hashes.
2. A separate job, with protected access, verifies the origin of the files
   and signs. `scripts/sign_images.sh` shows how to add signatures to
   finished images.
3. The key stays in an HSM or a signing service.
4. The release job publishes images, manifest, SBOM, and `*.buildinfo`.

A release is complete when another person can answer these questions from the
published files: which commits, which configuration, which packages, which
key?
