#include <stddef.h>
#include <stdint.h>
#include "sample.inc"

int venus_accessory_diff(const uint8_t *, size_t, const uint8_t *, size_t);

int main(void)
{
    uint8_t *bus = sample + 1, *child = bus + 23;
    if (venus_accessory_diff(NULL, 23, child, 101) != -1 ||
        venus_accessory_diff(bus, 23, NULL, 101) != -1)
        return 1;
    for (size_t i = 0; i <= 102; ++i) {
        if (i != 23 && venus_accessory_diff(bus, i, child, 101) != -1)
            return 2;
        if (i != 101 && venus_accessory_diff(bus, 23, child, i) != -1)
            return 2;
    }
    if (venus_accessory_diff(bus, SIZE_MAX, child, 101) != -1 ||
        venus_accessory_diff(bus, 23, child, SIZE_MAX) != -1)
        return 2;
    if (venus_accessory_diff(bus, 23, child, 101) != 0)
        return 3;
    for (size_t i = 0; i < 124; ++i) {
        int expected = i < 12 ? 1 : i < 21 ? 2 : i < 23 ? 32 :
                       i < 51 ? 4 : i < 87 ? 8 : i < 122 ? 16 : 32;
        for (unsigned bit = 1; bit <= 128; bit *= 2) {
            bus[i] ^= (uint8_t)bit;
            if (venus_accessory_diff(bus, 23, child, 101) != expected)
                return 4;
            bus[i] ^= (uint8_t)bit;
        }
    }
    for (unsigned mask = 0; mask < 64; ++mask) {
        const size_t where[] = {4, 17, 35, 74, 110, 123};
        for (size_t i = 0; i < 6; ++i)
            bus[where[i]] ^= (mask >> i) & 1;
        if (venus_accessory_diff(bus, 23, child, 101) != (int)mask)
            return 5;
        for (size_t i = 0; i < 6; ++i)
            bus[where[i]] ^= (mask >> i) & 1;
    }
    return 0;
}
