#include <stdint.h>
#include <stddef.h>

int venus_active_both(unsigned, unsigned, unsigned, const uint64_t *, size_t);

int main(void)
{
    const uint64_t values[] = {65535, 0, 320, 65534, 320};
    const uint64_t invalid[] = {320, UINT64_MAX};
    const uint64_t alias[] = {UINT64_C(0x100000140)};
    uint64_t limit[256];
    for (unsigned i = 0; i < 256; ++i)
        limit[i] = i;
    for (unsigned pin = 0; pin < 65535; ++pin) {
        for (size_t n = 0; n <= 5; ++n) {
            const int high = (pin == 0 && n >= 2) || (pin == 320 && n >= 3) ||
                             (pin == 65534 && n >= 4);
            if (venus_active_both(0, 3, pin, values, n) != high)
                return 1;
        }
    }
    if (venus_active_both(0, 3, 0, limit, 1) != 1)
        return 3;
    if (venus_active_both(0, 3, 320, invalid, 2) != -1 ||
        venus_active_both(0, 3, 320, alias, 1) != -1 ||
        venus_active_both(0, 3, 320, NULL, 1) != -1 ||
        venus_active_both(0, 3, 320, values, SIZE_MAX) != -1 ||
        venus_active_both(0, 3, 65535, values, 5) != -1 ||
        venus_active_both(0, 3, 65536, values, 5) != -1)
        return 2;
    if (venus_active_both(0, 3, 254, limit, 255) != 1 ||
        venus_active_both(0, 3, 255, limit, 255) != 0 ||
        venus_active_both(0, 3, 0, NULL, 0) != 0)
        return 3;
    if (venus_active_both(0, 3, 0, limit, 256) != -1)
        return 6;
    for (unsigned mask = 0; mask < 256; ++mask)
        if (venus_active_both(0, mask, 320, values, 5) != (mask == 3 ? 1 : -1))
            return 4;
    if (venus_active_both(1, 3, 320, values, 5) != -1 ||
        venus_active_both(0, 259, 320, values, 5) != -1)
        return 5;
    return 0;
}
