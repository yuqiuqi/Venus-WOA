/* Private vectors contain only bounded integers and independent expectations. */
#include "../tools/storage.h"
#include <vectors.inc>

int main(void)
{
    for (size_t i = 0; i < sizeof(cases) / sizeof(cases[0]); ++i) {
        const uint32_t *v = cases[i];
        int64_t actual;
        switch (v[0]) {
        case 0: actual = venus_overlap(v[1], v[2], v[3], v[4]); break;
        case 1: actual = venus_mask_match(v[1], v[2], v[3]); break;
        case 2: actual = venus_spi_match(v[1], v[2], v[3], v[4]); break;
        default: return 4;
        }
        if (actual != expected[i])
            return (int)v[0] + 1;
    }
    return 0;
}
