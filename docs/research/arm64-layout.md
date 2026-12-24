# ARM64 layout helper build and execution evidence

The [copied-field layout check](../../tools/layout.h) from [the baseline](https://github.com/yuqiuqi/Venus-WOA/tree/0e7d6c95cdd5d891f149b23f46a87c7779fd5d84) has a [C translation unit](../../tools/layout.c) with a single public function, venus_check. Input and result structures are 24 bytes each. The final fields start at byte 16. Only named fields are defined, so never serialize structure padding. No GOP pointer, MMIO, firmware or Windows service is involved.

| Output | What ran or was inspected | SHA-256 |
|---|---|---|
| layout.obj | Freestanding Windows ARM64 COFF, inspected only | cae0836fba82fa5df5cdeb38061778063fbd1a8c8d1c29f3191de230a3330e22 |
| linux-test | Static AArch64 Linux ELF under QEMU user mode | 5635dcb0f512124ec8f401e7c46dd09b6d24a7eb0a1f81e33514d3b2e2cde820 |

## Reproduce in an isolated Debian 13 amd64 workspace

Use a trusted checkout with LF endings, Python 3.12, GCC 14.2 with libubsan, Debian Clang, LLVM and LLD 19.1.7 (1:19.1.7-3+b1) and qemu-user 1:10.0.13+ds-0+deb13u1. The [package list](cross-packages.sha256) pins the eight private build dependencies downloaded for this run, including libpfm4. It does not lock the whole host. The package source was [Debian trixie main](https://snapshot.debian.org/archive/debian/20261221T000000Z/). Verify signed InRelease metadata with the Debian archive keyring and verify Packages against that metadata before using APT. The main amd64 uncompressed Packages SHA-256 was 2efd6103f013081f8118f4c9f228739bc97bff2e4e1de496f80458c7e72a24ac. No unchecked fallback or system installation is required.

Use a fresh private directory outside the checkout as BUILD. With the matching authenticated APT snapshot already provisioned, run from the repository root. Do not substitute newer packages to satisfy a failed digest.

~~~sh
set -eu
: "${BUILD:?Set an absolute path to a fresh private directory}"
ROOT=$PWD
(
  cd "$BUILD"
  mkdir packages deps
  (cd packages && apt-get download clang-19 llvm-19 libclang-cpp19 libllvm19 libclang-common-19-dev lld-19 libpfm4 qemu-user)
  sha256sum -c "$ROOT/docs/research/cross-packages.sha256"
  while read -r digest package; do
    dpkg-deb -x "$package" deps
  done < "$ROOT/docs/research/cross-packages.sha256"
)
export PATH="$BUILD/deps/usr/lib/llvm-19/bin:$BUILD/deps/usr/bin:$PATH"
export LD_LIBRARY_PATH="$BUILD/deps/usr/lib/x86_64-linux-gnu"
export TMPDIR="$BUILD"
sh tests/cross_layout.sh
python3 -B -m unittest discover -s tests
python3 -B -m tools.ledger
~~~

The [entry point](../../tests/cross_layout.sh) creates a private temporary output directory and prints its path. Inspect coff.txt, external.txt, asm.txt, elf.txt and linux-asm.txt there. Hash checks intentionally reject toolchain drift. Retain the outputs privately. Debian copyright files in the extracted usr/share/doc tree identify LLVM's Apache-2.0 license with LLVM exceptions and QEMU's overall GPL version 2 license with component-specific notices. See [LLVM licensing](https://llvm.org/docs/DeveloperPolicy.html#licensing) and [QEMU licensing](https://www.qemu.org/docs/master/about/license.html). No tool binary, third-party source, kit or machine-code artifact is included.

## What the checks establish

- The native GCC build runs the [matrix](../../tests/layout_matrix.c) under undefined behavior, strict bounds and object size sanitizers with recovery disabled. A separate AddressSanitizer trial encountered LeakSanitizer's tracing restriction and is excluded from passing checks.
- Clang's cl-compatible mode targets aarch64-pc-windows-msvc. /Brepro removes the variable timestamp, /Zl omits default library directives and /Gy- keeps the text together. Two builds compare byte for byte. LLVM reports IMAGE_FILE_MACHINE_ARM64 (0xAA64), optional header size zero, four sections, 120 bytes of text, zero relocations, one external definition and no undefined references or import entries. There is no DriverEntry or linked PE image.
- A separate Linux build uses a small [entry point](../../tests/linux_start.S) that returns the test result with the Linux exit syscall. The script compares all 30 instruction words for venus_check in the COFF disassembly and linked ELF before running the ELF. The guest syscall trace showed exit(0). Windows loader behavior, surrounding ABI integration and any driver callbacks remain untested.
- Each execution covers 5,376 combinations plus a null output case. The capacity oracle divides available bytes by the bytes per scanline pixel across 3,200 rows. Tests include undersized and padded buffers, extreme strides, invalid geometry and formats, and preservation of named outputs on failure. Nothing allocates a real framebuffer.

The [reservation split](display-reservation.md) still rules out treating a shared reservation as usable capacity. The [implementation gates](../implementation-gates.md) and all driver acceptance states remain separate from this pure arithmetic experiment.
