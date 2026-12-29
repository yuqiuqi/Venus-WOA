#include "bgrt.h"

static const struct {
    uint8_t table[58], header[56];
    venus_span image;
    int expected;
} cases[] = {
#include "logos.inc"
};

int main(void)
{
    const uint8_t *t = cases[0].table + 1, *h = cases[0].header + 1;
    const venus_span s = cases[0].image;
    if (venus_bgrt(t, SIZE_MAX, h, 54, s) != -1) return 11;
    if (venus_bgrt(t, 56, h, SIZE_MAX, s) != -1) return 12;
    if (venus_bgrt(NULL, 56, h, 54, s) != -1 || venus_bgrt(t, 56, NULL, 54, s) != -1)
        return 1;
    for (size_t n = 0; n <= 57; ++n) {
        if (n != 56 && venus_bgrt(t, n, h, 54, s) != -1)
            return 1;
        if (n != 54 && venus_bgrt(t, 56, h, n, s) != -1)
            return 1;
    }
    for (size_t i = 0; i < sizeof cases / sizeof cases[0]; ++i)
        if (venus_bgrt(cases[i].table + 1, 56, cases[i].header + 1, 54,
                       cases[i].image) != cases[i].expected)
            return 2;
    return 0;
}
