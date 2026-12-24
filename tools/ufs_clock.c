#include "ufs_clock.h"

static uint32_t word(const uint8_t *p)
{
    return ((uint32_t)p[0] << 24) | ((uint32_t)p[1] << 16)
        | ((uint32_t)p[2] << 8) | p[3];
}

int venus_ufs_clocks(const uint8_t *bytes, size_t size)
{
    static const uint8_t ids[] = {160, 16, 159, 175, 163, 0, 173, 169, 171};
    if (!bytes || size != 144)
        return 0;
    for (size_t i = 0; i < 9; ++i) {
        const uint8_t *p = bytes + i * 16;
        unsigned limited = i == 0 || i == 3 || i == 4;
        if (word(p) != (i == 5 ? 2u : 1u) || word(p + 4) != ids[i]
            || word(p + 8) != (limited ? 75000000u : 0u)
            || word(p + 12) != (limited ? 300000000u : 0u))
            return 0;
    }
    return 1;
}
