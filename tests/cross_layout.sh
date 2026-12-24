#!/bin/sh
# Run from the checkout root with the documented private toolchain.
set -eu
umask 077
OUT=$(mktemp -d)
printf 'Private output directory: %s\n' "$OUT"
export LC_ALL=C
clang --version
gcc --version
ld.lld --version
qemu-aarch64 --version
gcc -O2 -std=c11 -Wall -Wextra -Werror -fsanitize=undefined,bounds-strict,object-size -fno-sanitize-recover=all tools/layout.c tests/layout_matrix.c -o "$OUT/host"
"$OUT/host"
clang --driver-mode=cl --target=aarch64-pc-windows-msvc /Brepro /O2 /Gy- /Zl /std:c11 /W4 /WX /clang:-ffreestanding /c tools/layout.c /Fo"$OUT/layout.obj"
clang --driver-mode=cl --target=aarch64-pc-windows-msvc /Brepro /O2 /Gy- /Zl /std:c11 /W4 /WX /clang:-ffreestanding /c tools/layout.c /Fo"$OUT/repeat.obj"
cmp "$OUT/layout.obj" "$OUT/repeat.obj"
llvm-readobj --file-headers --sections --symbols --relocations --coff-imports "$OUT/layout.obj" > "$OUT/coff.txt"
llvm-nm --extern-only "$OUT/layout.obj" > "$OUT/external.txt"
test "$(cat "$OUT/external.txt")" = '00000000 T venus_check'
grep -Fq 'Machine: IMAGE_FILE_MACHINE_ARM64 (0xAA64)' "$OUT/coff.txt"
grep -Fq 'OptionalHeaderSize: 0' "$OUT/coff.txt"
printf '%s  %s\n' cae0836fba82fa5df5cdeb38061778063fbd1a8c8d1c29f3191de230a3330e22 "$OUT/layout.obj" | sha256sum -c -
llvm-objdump -d "$OUT/layout.obj" > "$OUT/asm.txt"
clang --target=aarch64-linux-gnu -O2 -std=c11 -Wall -Wextra -Werror -ffreestanding -c tools/layout.c -o "$OUT/layout.o"
clang --target=aarch64-linux-gnu -O2 -std=c11 -Wall -Wextra -Werror -ffreestanding -c tests/layout_matrix.c -o "$OUT/matrix.o"
clang --target=aarch64-linux-gnu -c tests/linux_start.S -o "$OUT/start.o"
ld.lld -static -e _start "$OUT/start.o" "$OUT/matrix.o" "$OUT/layout.o" -o "$OUT/linux-test"
llvm-readobj --file-headers "$OUT/linux-test" > "$OUT/elf.txt"
grep -Fq 'Machine: EM_AARCH64' "$OUT/elf.txt"
printf '%s  %s\n' 5635dcb0f512124ec8f401e7c46dd09b6d24a7eb0a1f81e33514d3b2e2cde820 "$OUT/linux-test" | sha256sum -c -
llvm-objdump -d --disassemble-symbols=venus_check "$OUT/linux-test" > "$OUT/linux-asm.txt"
python3 - "$OUT/asm.txt" "$OUT/linux-asm.txt" <<'PY'
import pathlib, re, sys

def words(path):
    data = pathlib.Path(path).read_text()
    result = re.findall(r"^\s*[0-9a-f]+:\s+([0-9a-f]{8})\s", data, re.M)
    if len(result) != 30 or "<venus_check>:" not in data:
        raise SystemExit("Unexpected layout function disassembly")
    return result

if words(sys.argv[1]) != words(sys.argv[2]):
    raise SystemExit("Target code differs")
PY
qemu-aarch64 -strace "$OUT/linux-test"
sha256sum "$OUT/layout.obj" "$OUT/linux-test"
echo 'Host and Linux AArch64 layout matrices passed. Windows object inspected only.'
