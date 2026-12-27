#include <stddef.h>
#include <stdint.h>

static uint32_t cell(const uint8_t *p)
{
    return ((uint32_t)p[0] << 24) | ((uint32_t)p[1] << 16) |
           ((uint32_t)p[2] << 8) | p[3];
}

/* One synthetic big-endian record. The caller resolves the frequency
 * provider and GIC parent, then selects the indexed resource pair.
 * Return only the MiCode boost comparison on a synthetic LUT word.
 * A match cannot establish that a row exists or represents a usable rate. */
int venus_epss_compare(const uint8_t *p, size_t size, uint32_t uid,
                       uint32_t provider, uint32_t word)
{
    if (!p || size != 40 || uid >= 8 || provider == 0 || provider == UINT32_MAX)
        return -1;
    uint32_t index = uid < 4 ? 0 : uid < 7 ? 1 : 2;
    uint32_t spi = index == 2 ? 19 : 30 + index;
    uint32_t limit = cell(p + 16);
    if (cell(p) != 0 || cell(p + 4) != uid * 256 || cell(p + 8) != provider ||
        cell(p + 12) != index || limit != 4 ||
        cell(p + 20) != 0x18591000u + index * 4096 || cell(p + 24) != 4096 ||
        cell(p + 28) != 0 || cell(p + 32) != spi || cell(p + 36) != 4)
        return -1;
    return ((word >> 16) & 7u) != limit;
}
