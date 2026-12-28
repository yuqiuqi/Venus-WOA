/* Inspect one detached, pre-virtual MU AArch64 descriptor. No firmware I/O.
 * Flags describe fields and boundaries only. They never attest a mapping. */
#include <stddef.h>
#include <stdint.h>

static uint64_t read64(const uint8_t *p)
{
    uint64_t v = 0;
    for (unsigned i = 0; i < 8; ++i)
        v |= (uint64_t)p[i] << (8*i);
    return v;
}

/* Caller supplies bytes readable octets. Reject unsupported profiles with -1. */
int venus_runtime_record(const uint8_t *p, size_t bytes, uint32_t version)
{
    if (!p || bytes != 48 || version != 1)
        return -1;
    const uint32_t type = (uint32_t)read64(p);
    const uint64_t start = read64(p+8);
    const uint64_t pages = read64(p+24);
    const uint64_t attr = read64(p+32);
    const uint64_t first = start >> 12;
    const uint64_t limit = (UINT64_C(1) << 52) - first;
    if (type >= 16 || read64(p+16) || (start & 4095) || !pages || pages > limit)
        return -1;

    int flags = (type == 5 || type == 6 || type == 13) ? 1 : 0;
    if (attr >> 63)
        flags |= 2;
    if (first & 15)
        flags |= 4;
    if ((first+pages) & 15)
        flags |= 8;
    if (type == 0 || type == 5 || type == 6 || type == 10)
        flags |= 16;
    return flags;
}
