#include "dfps.h"

static uint32_t word(const uint8_t *p)
{
    return (uint32_t)p[0] | ((uint32_t)p[1] << 8) |
           ((uint32_t)p[2] << 16) | ((uint32_t)p[3] << 24);
}

int venus_dfps_diff(const uint8_t *copy, size_t length, uint64_t query)
{
    if (!copy || length != 324)
        return -1;
    uint32_t count = word(copy);
    if (count > 16)
        return -1;

    int mask = 0;
    unsigned matches = 0;
    int seen = 0;
    for (uint32_t i = 0; i < count; ++i) {
        const uint8_t *entry = copy + 4 + 20 * i;
        uint32_t flag = word(entry);
        int exact = word(entry + 4) == query;
        if (exact)
            ++matches;
        if (!flag)
            mask |= 4;
        if (flag > 1)
            mask |= 8;
        if (!seen && (exact || !flag)) {
            seen = 1;
            if (!exact)
                mask |= 16;
            if (!flag)
                mask |= 32;
        }
    }
    if (matches == 0)
        mask |= 1;
    if (matches > 1)
        mask |= 2;
    return mask;
}
