# Venus resource differences and display handoff checks

This supplements the frozen [ledger](../offline-ledger.tsv). It leaves every gate unchanged. The [profile](../../tools/profile.py) checks declarations on three stock Lahaina trees with Venus overlay 27 and the Aloha Venus Android tree against selected iASL markers in the shared Venus/Haydn DSDT. It cannot establish the selected base, installed namespace, actual panel or Windows enumeration.

## GPU and display (V01, V03, V06, V07)

The KGSL chip field is 0x06060001, 0x06060001 and 0x06060000 in packed base order, then 0x06060001 in the Android reference. A single hardcoded revision would discard a candidate. GPU0 (QCOM1A36) lists MMU0, MMU1, IMM0, IMM1, PEP0, PMIC, PILC, RPEN, TREE and SCM0. Its _CRS returns ABUF. The following compares the first DT range with same-base Memory32Fixed entries and checks interrupt markers in the corresponding buffer. SPI numbers are shown with the usual +32 GIC offset. The comparison does not prove routing, register ownership or equivalent range semantics.

| DT block | ACPI device | Base | DT bytes | ACPI bytes | Interrupt |
|---|---|---:|---:|---:|---:|
| KGSL | GPU0 | 0x03d00000 | 0x40000 | 0x3f010 | 332 |
| SDE | GPU0 | 0x0ae00000 | 0x84000 | 0x200000 | 115 |
| GENI I2C | IC18 | 0x00884000 | 0x4000 | 0x4000 | 615 |

Do not extend or truncate resources using this table. Require authorized register boundaries, active revision, IORT and context assignments, GMU lifecycle and signed WDDM kernel and user components for a specified Windows build.

Both touch-linked K2 timings have 720 by 50 DSC slices, two per packet, 10 bits per component and 8 compressed bits per pixel. The 1440 by 3200 frame has two slice columns and 64 rows. These fields describe a compressed link. They establish neither HDR support nor framebuffer packing. Require the selected panel, mode transitions, brightness ownership and actual graphics handoff.

## Original host component

[layout.h](../../tools/layout.h) checks copied mode fields using the fixed RGB and BGR formats from [UEFI 2.10 section 12, Graphics Output Protocol](https://uefi.org/specs/UEFI/2.10/12_Protocols_Console_Support.html?highlight=graphics+output). It restricts geometry to the linked portrait profile, computes byte pitch from PixelsPerScanLine, checks full padded capacity and returns the red byte offset. A tightly packed frame takes 18,432,000 bytes. With 1,536 pixels per scanline it takes 19,660,800. Masked formats, BLT-only modes and other geometries are outside this helper. It neither reads nor maps a framebuffer. Even a successful check requires separate validation of the address, ownership and lifetime before any use.

Run on Linux with GCC 14 and Python 3.12 in a disposable checkout.

~~~sh
gcc -std=c11 -pedantic -Wall -Wextra -Werror -O2 -fsanitize=undefined -fno-sanitize-recover=all tests/test_layout.c -o layout-test && ./layout-test
python3 -B -m unittest discover -s tests
python3 -B -m tools.ledger
~~~

The synthetic C test runs on x86-64 with undefined behavior checks. It provides no Windows compilation, display emulation or runtime coverage.

## Other board interfaces

- **N09.** The enabled qcom,sn-nci child at 0x28 uses GENI I2C. IC18 (QCOM1A10) depends on PEP0. NFCD (NXP1001) names IC18 and 0x28. The DT controller frequency property is 1 MHz and the ACPI connection requests 400 kHz. These describe different scopes. Confirm supported rates independently. DT IRQ, VEN, FIRM and CLKREQ reference TLMM 87, 62, 86 and 63. NFCD lists interrupt 87 and GPIO I/O 63 and 62. Matching numbers do not identify function, polarity or secure element ownership. Require installed pin mapping, NCI transport version, signed binding and secure element policy.
- **E01.** The enabled Goodix declaration references TLMM 38 for IRQ, 39 for reset and 13 for power. A GPIO declaration cannot identify the protected transport. Require an authorized biometric service contract, sensor identity and Windows Hello integration.
- **C01–C04.** Slots 0 through 3 have (CCI controller, master, CSIPHY index) tuples (0,1,2), (0,0,5), (1,1,3), (1,0,4). These extend the [generic slot links](audio-radio.md). Require module IDs, CSI lane maps and licensed ISP and calibration contracts before assigning retail cameras.
- **S01–S06.** The enabled SSC node names slpi. Require an authorized service inventory with sensor IDs, reports, coordinate transforms and wake policy.
- **P01–P07.** PMIC GLINK names PMIC_RTR_ADSP_APPS and msm/adsp/charger_pd. The charger declares wireless support, an idt9412.bin name and four mitigation entries. No firmware file was obtained. A filename cannot identify the fitted silicon. Require versioned service ownership, telemetry units, protection semantics and certified power profiles. No charge rate, fault response or thermal threshold is inferred.

## Private reproduction

Use the pinned [UFS inputs and tools](ufs-storage.md), iASL 20250404 and fdtoverlay 1.7.2. Set SAMPLES to the trusted private samples directory and MERGED to a fresh private output path outside the checkout. To reuse an existing verified cache, run only the profile command with its path. The profile checks all three [merged hashes](../../tools/boot.py) and both reference hashes before parsing the respective files.

~~~sh
set -eu
: "${SAMPLES:?}" "${MERGED:?}"
python3 -B - "$SAMPLES" "$MERGED" <<'PY'
from pathlib import Path
import subprocess, sys
from tools import boot, ufs
root, out = map(Path, sys.argv[1:])
out.mkdir(mode=0o700)
def stock(name):
    return ufs.verify(boot.read(root / "stock-selective", name), ufs.PINS["stock-selective/" + name])
(out / "entry.dtbo").write_bytes(ufs.overlay(stock("dtbo.img")))
bases = list(ufs.split(stock("dtb.img")))
for i, digest in enumerate(boot.MERGED):
    (out / "base.dtb").write_bytes(bases[i])
    name = f"m{i}.dtb"
    subprocess.run(["fdtoverlay", "-i", "base.dtb", "-o", name, "entry.dtbo"],
                   cwd=out, check=True, timeout=300)
    ufs.verify(boot.read(out, name), digest)
PY
python3 -B -m tools.profile "$SAMPLES" "$MERGED"
~~~

Expected stdout SHA-256 including LF is 80dd3c0c3068ce5df47dc276088acf3bcc464a23b5d1fa7266d80f848d1dfd7b. This independent supplement is outside the six saved ledger receipts.

## Windows build boundary

The Linux x86-64 cloud host had GCC 14.2, no cl, MSBuild, dotnet, qemu-system-aarch64 or qemu-aarch64 on PATH and no /dev/kvm. Software translation alone would not model SM8350. [Microsoft's WDK guidance](https://learn.microsoft.com/en-us/windows-hardware/drivers/download-the-wdk) documents ARM64 support and the requirement for matching SDK and WDK build numbers. The [ARM64 10.0.28000.2526 package terms](https://www.nuget.org/packages/Microsoft.Windows.WDK.ARM64/10.0.28000.2526/License) are pre-release and specify on-premises use with live-environment restrictions. Authorization for this cloud host was not established. No kit was installed or license accepted. A future native build needs an approved Windows build environment, applicable licenses, a matching toolchain and target OS, and a supported driver interface. No Windows image or vendor package is included.
