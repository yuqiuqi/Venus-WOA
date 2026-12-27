#include <stddef.h>
#include <stdint.h>

static uint32_t cell(const uint8_t *p)
{
    return ((uint32_t)p[0] << 24) | ((uint32_t)p[1] << 16) |
           ((uint32_t)p[2] << 8) | p[3];
}

/* One exclusive active-high consumer and one resolved three-cell GIC SPI.
 * Return -1 for unsupported input, bit 0 for number and bit 1 for trigger
 * disagreement. Equal fields alone establish neither ownership nor safety. */
int venus_scss_diff(const uint8_t *a, size_t na, const uint8_t *dt, size_t nd)
{
    if (!a || !dt || na != 11 || nd != 12)
        return -1;
    if (a[0] != 137 || a[1] != 6 || a[2] != 0 ||
        (a[3] != 1 && a[3] != 3) || a[4] != 1 ||
        a[9] != 121 || a[10] != 0)
        return -1;

    uint32_t gsi = a[5] | ((uint32_t)a[6] << 8) |
                   ((uint32_t)a[7] << 16) | ((uint32_t)a[8] << 24);
    uint32_t kind = cell(dt), spi = cell(dt + 4), sense = cell(dt + 8);
    if (gsi < 32 || gsi > 1019 || kind != 0 || spi > 987 ||
        (sense != 1 && sense != 4))
        return -1;
    int delta = gsi != spi + 32;
    if ((a[3] == 3) != (sense == 1))
        delta |= 2;
    return delta;
}
