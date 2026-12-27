/* P06/P07. Inspect detached synthetic wait records only. Each consists
 * of a 12-byte Windows-style input and an 8-byte elapsed interval in
 * 100 ns units. The caller must establish observation identity, sample
 * validity, consistent units, time origin and freshness independently.
 * No device operations or queue decisions. */
#include <stddef.h>
#include <stdint.h>

static uint32_t word(const uint8_t *p)
{
    return (uint32_t)p[0] | ((uint32_t)p[1] << 8) |
           ((uint32_t)p[2] << 16) | ((uint32_t)p[3] << 24);
}

/* -1 rejects the entire batch. Each set bit indicates an observation
 * outside its inclusive window or at/past its finite timeout. */
int64_t venus_wait_mask(const uint8_t *p, size_t length, uint32_t sample)
{
    if (!p || !length || length > 640 || length % 20)
        return -1;
    uint32_t bits = 0;
    for (size_t i=0; i<length/20; ++i, p+=20) {
        uint32_t ms = word(p);
        uint32_t low = word(p+4), high = word(p+8);
        uint64_t age = word(p+12) | ((uint64_t)word(p+16) << 32);
        if (low > high || age > INT64_MAX)
            return -1;
        int finite = ms != UINT32_MAX;
        if (finite && ms > UINT32_MAX / 10000u)
            return -1;
        if (sample < low || sample > high || (finite && age >= (uint64_t)ms * 10000u))
            bits |= UINT32_C(1) << i;
    }
    return bits;
}
