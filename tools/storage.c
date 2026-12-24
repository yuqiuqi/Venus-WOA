#include "storage.h"

int64_t venus_overlap(uint32_t a, uint32_t n, uint32_t b, uint32_t m)
{
    if (!n || !m || n - 1 > UINT32_MAX - a || m - 1 > UINT32_MAX - b)
        return -1;
    uint32_t first = a > b ? a : b;
    uint32_t left = a + (n - 1);
    uint32_t right = b + (m - 1);
    uint32_t last = left < right ? left : right;
    return last < first ? 0 : (int64_t)last - first + 1;
}

int venus_mask_match(uint32_t stream, uint32_t mask, uint32_t output)
{
    if ((stream | mask | output) > UINT16_MAX)
        return -1;
    return (stream | mask) == (output | mask);
}

int venus_spi_match(uint32_t kind, uint32_t number, uint32_t flags, uint32_t gsi)
{
    if (kind != 0 || number >= 988 || flags != 4 || gsi < 32 || gsi >= 1020)
        return -1;
    return number == gsi - 32;
}
