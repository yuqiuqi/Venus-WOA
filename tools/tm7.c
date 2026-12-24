#include "tm7.h"

int venus_tm7_slot(const uint32_t *ids, size_t count, uint32_t sid, uint32_t channel)
{
    static const uint32_t profile[] = {68, 324, 326, 327, 839, 842, 843, 1099};
    if (!ids || count != 8 || sid > 4 || channel > 255)
        return -1;

    unsigned seen = 0;
    int slot = -1;
    for (unsigned i = 0; i < 8; ++i) {
        unsigned j = 0;
        while (j < 8 && profile[j] != ids[i])
            ++j;
        if (j == 8 || (seen & (1u << j)))
            return -1;
        seen |= 1u << j;
        if (ids[i] == ((sid << 8) | channel))
            slot = (int)i;
    }
    return slot;
}
