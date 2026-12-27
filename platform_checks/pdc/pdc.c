#include <stddef.h>
#include <stdint.h>

/* Input must contain count readable triples. Limits describe this snapshot
 * only. Return a parent SPI cell, -2 for no match, or -1 for a bad table. */
int venus_pdc_spi(const uint32_t (*ranges)[3], size_t count, uint32_t pin)
{
    if (!ranges || !count || count > 13)
        return -1;
    int result = -2;
    for (size_t i = 0; i < count; ++i) {
        uint32_t a = ranges[i][0], b = ranges[i][1], n = ranges[i][2];
        if (!n || a >= 168 || b >= 728 || n > 168 - a || n > 728 - b)
            return -1;
        uint32_t end = a + n, limit = b + n;
        for (size_t j = 0; j < i; ++j) {
            uint32_t x = ranges[j][0], y = ranges[j][1], span = ranges[j][2];
            if ((a < x + span && x < end) || (b < y + span && y < limit))
                return -1;
        }
        if (pin >= a && pin < end)
            result = (int)(b + (pin - a));
    }
    return result;
}
