#include <stdint.h>
#include <stddef.h>

/* Match only the complete local profile. The caller supplies a readable
 * span and an independent bitmap of expected function start interfaces. */
int venus_winusb_profile(const uint8_t *p, size_t length, unsigned expected)
{
    if (!p || length < 40 || length > 208)
        return 0;
    if (length != 16 + 24u * p[8] || p[0] != length || p[1] || p[2] || p[3] ||
        p[4] || p[5] != 1 || p[6] != 4 || p[7])
        return 0;
    for (unsigned j = 9; j < 16; ++j)
        if (p[j])
            return 0;

    unsigned seen = 0, last = 0;
    for (size_t offset = 16; offset < length; offset += 24) {
        const uint8_t *q = p + offset;
        if (q[0] >= 8 || q[1] != 1)
            return 0;
        unsigned bit = 1u << q[0];
        if (bit <= last)
            return 0;
        last = bit;
        seen |= bit;
        for (unsigned j = 0; j < 6; ++j)
            if (q[2 + j] != "WINUSB"[j])
                return 0;
        for (unsigned j = 8; j < 24; ++j)
            if (q[j])
                return 0;
    }
    return seen == expected;
}
