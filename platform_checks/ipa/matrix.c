#include <stddef.h>
#include <stdint.h>

int venus_ipa_resources(const uint8_t *, size_t);

static const struct example { uint8_t raw[44]; int result; } cases[] = {
#include "oracle.inc"
};

int main(void)
{
    uint8_t copy[46] = {0};
    uint8_t *p = copy + 1;
    for (unsigned n = 0; n < 44; ++n)
        p[n] = cases[0].raw[n];
    if (venus_ipa_resources(NULL,44) != -1)
        return 1;
    for (unsigned n = 0; n <= 45; ++n)
        if (n != 44 && venus_ipa_resources(p,n) != -1)
            return 1;
    if (venus_ipa_resources(p,SIZE_MAX) != -1)
        return 1;
    if (venus_ipa_resources(p,44) != 124)
        return 2;
    const unsigned fixed[] = {0,1,2,3,12,13,14,16,21,22,23,24,33,34,35,37,42,43};
    for (unsigned n = 0; n < sizeof fixed / sizeof fixed[0]; ++n)
        for (unsigned bit = 1; bit < 256; bit *= 2) {
            p[fixed[n]] ^= (uint8_t)bit;
            if (venus_ipa_resources(p,44) != -1)
                return 3;
            p[fixed[n]] ^= (uint8_t)bit;
        }
    for (unsigned i = 0; i < sizeof cases / sizeof cases[0]; ++i)
        if (venus_ipa_resources(cases[i].raw,44) != cases[i].result)
            return 4;
    return 0;
}
