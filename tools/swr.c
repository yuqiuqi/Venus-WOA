#include "swr.h"

int venus_tx_index(const uint8_t *data, size_t size)
{
    if (!data || size != 32)
        return -1;
    /* Only the low byte of each cell is used in this specific profile. */
    for (size_t i = 0; i < size; i += 4)
        if (data[i] || data[i + 1] || data[i + 2])
            return -1;

    const unsigned type = data[7];
    if (type < 17 || type > 29 || data[15] != 0)
        return -1;
    const unsigned index = type == 17 ? 6 : type - 18;
    const unsigned port = index < 4 ? index / 2 : 1 + index / 4;
    const unsigned bit = index < 4 ? index % 2 : index % 4;
    if (data[3] != port || data[11] != (1u << bit) || data[19] != 34 + index)
        return -1;
    if (data[23] != 1 + index / 4 || data[27] != data[19] ||
        data[31] != (1u << (index % 4)))
        return -1;
    return (int)index;
}
