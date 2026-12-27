/* Passive two-range comparison in an otherwise vacant synthetic map. */
#include <stdint.h>

int venus_gcd_pair(uint64_t base, uint64_t size, unsigned typed, unsigned owned,
                   uint64_t next, uint64_t length, unsigned bits)
{
    if (!bits || bits > 63 || typed > 1 || owned > 1 || !size || !length)
        return -1;
    const uint64_t limit = UINT64_C(1) << bits;
    if (base >= limit || next >= limit || size > limit - base || length > limit - next)
        return -1;
    if (!(typed || owned) || base + size <= next || next + length <= base)
        return 0;
    int conflict = 1;
    if (next < base)
        conflict |= 2;
    if (next + length > base + size)
        conflict |= 4;
    return conflict;
}
