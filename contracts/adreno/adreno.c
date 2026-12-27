#include <stddef.h>
#include <stdint.h>

/* Each row is a 32-bit base and byte count. Keep every descriptor index,
 * including duplicates. Containment alone never authorizes access. */
int venus_adreno_coverage(const uint32_t (*rows)[2], size_t count,
                          uint32_t base, uint32_t size)
{
    if (!rows || !count || count > 7 || !size)
        return -1;
    uint64_t last = (uint64_t)base + size - 1;
    if (last > UINT32_MAX)
        return -1;
    int result = 0;
    for (unsigned i = 0; i < count; ++i) {
        uint32_t start = rows[i][0], length = rows[i][1];
        if (!length)
            return -1;
        uint64_t end = (uint64_t)start + length - 1;
        if (end > UINT32_MAX)
            return -1;
        if (start <= last && base <= end) {
            unsigned shift = base >= start && last <= end ? 0 : 8;
            result |= 1 << (i + shift);
        }
    }
    return result;
}
