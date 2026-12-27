#include <stddef.h>
#include <stdint.h>
#include "cases.inc"

int venus_adreno_coverage(const uint32_t (*)[2], size_t, uint32_t, uint32_t);

int main(void)
{
    static const uint32_t bad[][2] = {{0, 4}, {2, 0}};
    static const uint32_t wrap[][2] = {{0, 4}, {UINT32_MAX, 2}};
    if (venus_adreno_coverage(NULL, 1, 0, 1) != -1 ||
        venus_adreno_coverage(windows, 0, 0, 1) != -1 ||
        venus_adreno_coverage(windows, 8, 0, 1) != -1 ||
        venus_adreno_coverage(windows, SIZE_MAX, 0, 1) != -1 ||
        venus_adreno_coverage(windows, 7, 1, 0) != -1 ||
        venus_adreno_coverage(windows, 7, UINT32_MAX, 2) != -1 ||
        venus_adreno_coverage(bad, 2, 0, 1) != -1 ||
        venus_adreno_coverage(wrap, 2, 0, 1) != -1)
        return 1;
    for (unsigned i = 0; i < sizeof cases / sizeof cases[0]; ++i)
        if (venus_adreno_coverage(windows, 7, cases[i].base, cases[i].size) != cases[i].result)
            return 2;

    /* Byte membership oracle including duplicates, nesting and the top byte. */
    static const uint32_t tiny[][2] = {
        {0, 5}, {3, 2}, {3, 2}, {8, 1}, {12, 4}, {UINT32_MAX-4, 5}, {UINT32_MAX, 1}
    };
    for (unsigned count = 1; count <= 7; ++count)
        for (unsigned i = 0; i < 32; ++i) {
            uint32_t start = i < 16 ? i : UINT32_MAX - (31 - i);
            for (unsigned n = 1; n <= 16 && n - 1 <= UINT32_MAX - start; ++n) {
                int expected = 0;
                for (unsigned j = 0; j < count; ++j) {
                    unsigned hits = 0;
                    for (unsigned k = 0; k < n; ++k)
                        for (unsigned m = 0; m < tiny[j][1]; ++m)
                            hits += start + k == tiny[j][0] + m;
                    if (hits)
                        expected |= 1 << (j + (hits == n ? 0 : 8));
                }
                if (venus_adreno_coverage(tiny, count, start, n) != expected)
                    return 3;
            }
        }
    return 0;
}
