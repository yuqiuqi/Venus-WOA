#include <stddef.h>
#include <stdint.h>

static uint64_t read_be64(const uint8_t *p)
{
    uint64_t value = 0;
    for (unsigned i = 0; i < 8; ++i)
        value = (value << 8) | p[i];
    return value;
}

/* Three readable 16-byte reg properties in ADSP, SLPI, CDSP order.
 * Bits 0..8 are row-major intersections, 9..11 exact owner matches,
 * 12..14 bytes outside the union. Invalid layouts return -1. */
int venus_dsp_map(const uint8_t *data, size_t size)
{
    static const uint32_t starts[] = {0x86100000, 0x89a00000, 0x8c900000};
    static const uint32_t stops[] = {0x89a00000, 0x8c900000, 0x8e700000};
    const uint64_t low = 0x85200000, high = 0x9b800000;
    if (!data || size != 48)
        return -1;
    int mask = 0;
    for (unsigned i = 0; i < 3; ++i) {
        uint64_t a = read_be64(data + 16*i);
        uint64_t length = read_be64(data + 16*i + 8);
        if (!length || a < low || a >= high || length > high - a)
            return -1;
        uint64_t end = a + length;
        for (unsigned j = 0; j < i; ++j) {
            uint64_t x = read_be64(data + 16*j);
            uint64_t y = x + read_be64(data + 16*j + 8);
            if (a < y && x < end)
                return -1;
        }
        for (unsigned k = 0; k < 3; ++k)
            if (a < stops[k] && starts[k] < end)
                mask |= 1 << (3*i + k);
        if (a == starts[i] && end == stops[i])
            mask |= 1 << (9 + i);
        if (a < starts[0] || end > stops[2])
            mask |= 1 << (12 + i);
    }
    return mask;
}
