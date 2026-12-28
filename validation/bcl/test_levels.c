#include <stdint.h>
#include <stddef.h>
#include "cases.inc"

int venus_bcl_ppid(uint32_t, const uint8_t *, size_t, const uint8_t *, size_t);

int main(void)
{
    for (unsigned s = 2; s <= 3; ++s) {
        uint8_t *irq = events[s-2];
        if (venus_bcl_ppid(s, names, 27, irq, 48) != expected[s-2])
            return 1;
        if (venus_bcl_ppid(s, NULL, 27, irq, 48) != -1 ||
            venus_bcl_ppid(s, names, 27, NULL, 48) != -1 ||
            venus_bcl_ppid(s, names, SIZE_MAX, irq, 48) != -1 ||
            venus_bcl_ppid(s, names, 27, irq, SIZE_MAX) != -1)
            return 2;
        for (unsigned i = 0; i < 50; ++i) {
            if ((i != 27 && venus_bcl_ppid(s, names, i, irq, 48) != -1) ||
                (i != 48 && venus_bcl_ppid(s, names, 27, irq, i) != -1))
                return 2;
        }
        uint32_t bad[] = {0, 1, 5-s, 4, s+256, UINT32_MAX};
        for (unsigned i = 0; i < sizeof bad / sizeof bad[0]; ++i)
            if (venus_bcl_ppid(bad[i], names, 27, irq, 48) != -1)
                return 3;
        for (unsigned i = 0; i < 75; ++i) {
            uint8_t *p = i < 27 ? names+i : irq+(i-27);
            for (unsigned j = 1; j < 256; ++j) {
                *p ^= (uint8_t)j;
                if (venus_bcl_ppid(s, names, 27, irq, 48) != -1)
                    return i < 27 ? 4 : 5;
                *p ^= (uint8_t)j;
            }
        }
    }
    if (venus_bcl_ppid(4, names, 27, events[2], 48) != -1 ||
        venus_bcl_ppid(1, names, 27, events[3], 48) != -1)
        return 6;
    return 0;
}
