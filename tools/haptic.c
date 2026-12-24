#include "haptic.h"

int venus_haptic_diff(const uint32_t *values, size_t count)
{
    uint32_t labels[16] = {0};
    unsigned diff = 0;
    if (!values || count != 96)
        return -1;
    for (unsigned view = 0; view < 2; ++view) {
        unsigned seen = 0;
        for (unsigned row = 0; row < 16; ++row) {
            const uint32_t *r = values + 48 * view + 3 * row;
            uint32_t provider = r[0], id = r[1], index;
            if (provider > 1)
                return -1;
            if (provider == 0) {
                if (id >= 6)
                    return -1;
                index = id;
            } else {
                if (id >= 10)
                    return -1;
                index = 6 + id;
            }
            unsigned bit = 1u << index;
            if (seen & bit)
                return -1;
            seen |= bit;
            if (view == 0)
                labels[index] = r[2];
            else if (labels[index] != r[2])
                diff |= bit;
        }
    }
    return (int)diff;
}
