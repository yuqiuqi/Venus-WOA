/* Pure comparison of two byte ranges. No pointers or map mutation. */
#include <stdint.h>

int venus_interval_relation(uint64_t a, uint64_t n, uint64_t b, uint64_t m)
{
    if (!n || !m || n - 1 > UINT64_MAX - a || m - 1 > UINT64_MAX - b)
        return -1;
    const uint64_t last_a = a + (n - 1);
    const uint64_t last_b = b + (m - 1);
    if (last_a < b || last_b < a)
        return 0;
    int bits = 1;
    if (a <= b && last_a >= last_b)
        bits |= 2;
    if (b <= a && last_b >= last_a)
        bits |= 4;
    return bits;
}
