#include "finger.h"

int64_t venus_finger(const uint8_t *data, size_t size)
{
    if (!data || size != 8)
        return -1;
    const int64_t kind = data[0] >> 4;
    const int64_t slot = data[1] >> 4;
    if ((kind != 1 && kind != 2) || (data[1] & 15) != 1 || slot >= 10)
        return -1;

    /* Unswapped raw coordinates. Reject excursions before any clamping. */
    const int64_t x = data[2] + 256 * (data[3] & 15);
    const int64_t y = (data[3] >> 4) + 16 * data[4];
    if (x >= 1440 || y >= 3200)
        return -1;
    return (kind << 48) | (slot << 32) | (x << 16) | y;
}
