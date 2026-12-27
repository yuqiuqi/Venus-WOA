#include <stdint.h>
#include "cases.inc"

int venus_hrv_compare(uint32_t, uint32_t, uint32_t, uint32_t);

int main(void)
{
    if (venus_hrv_compare(0, 0, 65536, 0) != -1 ||
        venus_hrv_compare(256, 1u << 20, UINT32_MAX, 7) != -1)
        return 1;
    for (unsigned i = 0; i < sizeof cases / sizeof cases[0]; ++i) {
        if (venus_hrv_compare(cases[i].t, cases[i].j, cases[i].f, cases[i].rev) != cases[i].flags)
            return 2;
        for (unsigned b = 0; b < 32; ++b)
            if (venus_hrv_compare(cases[i].t, cases[i].j, cases[i].f,
                                  cases[i].rev ^ (1u << b)) != cases[i].flags + 4)
                return 2;
    }
    for (unsigned t = 0; t < 256; ++t)
        for (unsigned family = 0; family < 65536; ++family) {
            unsigned want = t % 16 + (family == 105 ? 6144 : 0);
            if (venus_hrv_compare(t, 0xfffff, family, want) != 0)
                return 3;
        }
    return 0;
}
