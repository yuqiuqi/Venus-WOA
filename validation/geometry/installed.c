/* Compile-only with separately approved Windows ARM64 kit headers. */
#if !defined(_WIN64) || !defined(_M_ARM64) || defined(_M_ARM64EC)
#error venus:plain_windows_arm64_required
#endif
#include <stddef.h>
#include <windows.h>
#include <winioctl.h>

#define FIELD(t, f, off, width) \
    _Static_assert(offsetof(t, f) == (off) && sizeof(((t *)0)->f) == (width), #t "." #f)

typedef STORAGE_READ_CAPACITY Capacity;
typedef STORAGE_ACCESS_ALIGNMENT_DESCRIPTOR Alignment;
_Static_assert(sizeof(Capacity) == 32 && sizeof(Alignment) == 28, "sizes");
FIELD(Capacity, Version, 0, 4);
FIELD(Capacity, Size, 4, 4);
FIELD(Capacity, BlockLength, 8, 4);
FIELD(Capacity, NumberOfBlocks, 16, 8);
FIELD(Capacity, DiskLength, 24, 8);
FIELD(Alignment, Version, 0, 4);
FIELD(Alignment, Size, 4, 4);
FIELD(Alignment, BytesPerLogicalSector, 16, 4);
FIELD(Alignment, BytesPerPhysicalSector, 20, 4);
FIELD(Alignment, BytesOffsetForSectorAlignment, 24, 4);
