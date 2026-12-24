#include "usb_irq.h"

int venus_usb_irq_diff(const uint8_t *data, size_t size,
                       const uint32_t *route, size_t count)
{
    static const uint8_t flags[] = {9, 25, 25, 27, 27};
    uint32_t seen[5];
    int mismatch = 0;
    if (!data || !route || (count != 2 && count != 5) || size != count * 9 + 2)
        return -1;
    if (data[size - 2] != 0x79 || data[size - 1] != 0)
        return -1;
    for (size_t i = 0; i < count; ++i) {
        const uint8_t *p = data + 9 * i;
        if (p[0] != 0x89 || p[1] != 6 || p[2] || p[3] != flags[i] || p[4] != 1)
            return -1;
        uint32_t id = p[5] | ((uint32_t)p[6] << 8) | ((uint32_t)p[7] << 16)
            | ((uint32_t)p[8] << 24);
        if (id < 32 || id >= 1020 || route[i] < 32 || route[i] >= 1020)
            return -1;
        for (size_t j = 0; j < i; ++j) {
            if (seen[j] == id || route[j] == route[i])
                return -1;
        }
        seen[i] = id;
        if (id != route[i])
            mismatch |= 1 << i;
    }
    return mismatch;
}
