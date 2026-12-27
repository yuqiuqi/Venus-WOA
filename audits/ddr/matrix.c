#include <stdint.h>

int venus_interval_relation(uint64_t, uint64_t, uint64_t, uint64_t);

/* Test membership by enumerating small sets rather than comparing endpoints. */
int main(void)
{
    for (unsigned a = 0; a < 8; ++a)
        for (unsigned n = 1; n <= 8; ++n)
            for (unsigned b = 0; b < 8; ++b)
                for (unsigned m = 1; m <= 8; ++m) {
                    unsigned x = ((1U << n) - 1) << a;
                    unsigned y = ((1U << m) - 1) << b;
                    int want = (x & y ? 1 : 0) | ((x & y) == y ? 2 : 0) |
                               ((x & y) == x ? 4 : 0);
                    if (venus_interval_relation(a, n, b, m) != want)
                        return 1;
                    uint64_t top = UINT64_MAX - 14;
                    if (venus_interval_relation(top+a, n, top+b, m) != want)
                        return 2;
                }
    if (venus_interval_relation(0, 0, 0, 1) != -1 ||
        venus_interval_relation(0, 1, 0, 0) != -1 ||
        venus_interval_relation(0, 1, 1, 0) != -1 ||
        venus_interval_relation(UINT64_MAX, 2, 0, 1) != -1 ||
        venus_interval_relation(0, 1, 2, UINT64_MAX) != -1)
        return 3;
    if (venus_interval_relation(1, UINT64_MAX, 0, UINT64_MAX) != 1 ||
        venus_interval_relation(0, UINT64_MAX, UINT64_MAX, 1) != 0 ||
        venus_interval_relation(0, 1, 1ULL << 32, 1) != 0 ||
        venus_interval_relation(0, (1ULL << 32)+4, (1ULL << 32)+2, 2) != 3)
        return 4;
    return 0;
}
