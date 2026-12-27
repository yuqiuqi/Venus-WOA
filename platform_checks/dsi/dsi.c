#include <stdint.h>
#include <stddef.h>

/* Eight host-order base/length pairs in a readable span. Pure geometry.
 * Bits 0..6 record containment in the first pair. Bits 7..27 record
 * intersections among the seven remaining pairs in lexicographic order. */
int venus_dsi_ranges(const uint32_t *v, size_t count)
{
    if (!v || count != 16)
        return -1;
    for (unsigned i = 0; i < 16; i += 2)
        if (!v[i+1] || (uint64_t)v[i] + v[i+1] > (UINT64_C(1) << 32))
            return -1;

    uint64_t limit = (uint64_t)v[0] + v[1];
    unsigned result = 0, bit = 7;
    for (unsigned i = 2; i < 16; i += 2) {
        uint64_t end = (uint64_t)v[i] + v[i+1];
        if (v[i] >= v[0] && end <= limit)
            result |= 1u << (i/2 - 1);
        for (unsigned j = i+2; j < 16; j += 2) {
            uint64_t other = (uint64_t)v[j] + v[j+1];
            if (v[j] < end && v[i] < other)
                result |= 1u << bit;
            ++bit;
        }
    }
    return (int)result;
}
