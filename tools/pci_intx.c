#include "pci_intx.h"

static uint32_t cell(const uint8_t *p)
{
    return ((uint32_t)p[0] << 24) | ((uint32_t)p[1] << 16) |
           ((uint32_t)p[2] << 8) | p[3];
}

int venus_pci_intx(const uint8_t *map, size_t bytes, uint32_t parent, uint32_t pin)
{
    if (!map || bytes != 160 || parent == 0 || parent == UINT32_MAX || pin >= 4)
        return -1;

    /* Selector zero is the bridge-global interrupt. Validate every row,
     * including those after the requested pin, before returning a number. */
    int id = -1;
    for (uint32_t i = 0; i < 5; ++i) {
        const uint8_t *r = map + i * 32;
        uint32_t spi = cell(r + 24);
        if (cell(r) || cell(r + 4) || cell(r + 8) || cell(r + 12) != i ||
            cell(r + 16) != parent || cell(r + 20) != 0 ||
            spi >= 988 || cell(r + 28) != 4)
            return -1;
        if (i == pin + 1)
            id = (int)spi + 32;
    }
    return id;
}
