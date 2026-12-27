#include <stddef.h>
#include <stdint.h>
#include "cases.inc"

int venus_pdc_spi(const uint32_t (*)[3], size_t, uint32_t);

int main(void)
{
    static const uint32_t bad[][2][3] = {
        {{0, 10, 1}, {1, 11, 0}},
        {{0, 10, 1}, {0, 11, 1}},
        {{0, 10, 1}, {1, 10, 1}},
        {{0, 10, 1}, {167, 11, 2}},
        {{0, 10, 1}, {1, 727, 2}},
        {{0, 10, 1}, {UINT32_MAX, 11, 1}},
        {{0, 10, 1}, {1, UINT32_MAX, 1}},
        {{0, 10, 1}, {1, 11, UINT32_MAX}}
    };
    if (venus_pdc_spi(NULL, 1, 0) != -1 ||
        venus_pdc_spi(ranges, 0, 0) != -1 ||
        venus_pdc_spi(ranges, 14, 0) != -1 ||
        venus_pdc_spi(ranges, SIZE_MAX, 0) != -1)
        return 1;
    for (size_t i = 0; i < sizeof bad / sizeof bad[0]; ++i)
        if (venus_pdc_spi(bad[i], 2, 0) != -1)
            return 2;
    for (size_t i = 0; i < sizeof expected / sizeof expected[0]; ++i)
        if (venus_pdc_spi(ranges, 13, (uint32_t)i) != expected[i])
            return 3;
    static const uint32_t gap[][3] = {{166, 726, 2}, {0, 0, 1}};
    if (venus_pdc_spi(gap, 2, 0) != 0 ||
        venus_pdc_spi(gap, 2, 1) != -2 ||
        venus_pdc_spi(gap, 2, 167) != 727 ||
        venus_pdc_spi(gap, 2, 168) != -2 ||
        venus_pdc_spi(gap, 2, UINT32_MAX) != -2)
        return 4;
    return 0;
}
