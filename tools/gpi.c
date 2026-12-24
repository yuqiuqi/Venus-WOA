#include "gpi.h"

static uint32_t cell(const uint8_t *p)
{
    return ((uint32_t)p[0] << 24) | ((uint32_t)p[1] << 16)
         | ((uint32_t)p[2] << 8) | p[3];
}

int venus_gpi_pair(const uint8_t *data, size_t bytes, uint32_t provider,
                   uint32_t engine, uint32_t protocol)
{
    if (!data || bytes != 48 || provider == 0 || provider == UINT32_MAX)
        return 0;
    if (engine != 1 && engine != 3 && engine != 6)
        return 0;
    if (protocol != 1 && protocol != 3)
        return 0;
    for (uint32_t channel = 0; channel < 2; ++channel) {
        const uint8_t *r = data + 24 * channel;
        if (cell(r) != provider || cell(r + 4) != channel ||
            cell(r + 8) != engine || cell(r + 12) != protocol ||
            cell(r + 16) != 64 || cell(r + 20) != 0)
            return 0;
    }
    return 1;
}
