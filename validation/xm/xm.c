/* Detached comparisons only. No reading, command, recommendation or retry. */
#include <stdint.h>
#include <stddef.h>

static uint32_t word(const uint8_t *p)
{
    return (uint32_t)p[0] | (uint32_t)p[1]<<8 | (uint32_t)p[2]<<16 | (uint32_t)p[3]<<24;
}

/* Caller has separately established source family, direction and correlation.
 * One means only a matching scalar envelope. Never infer identity by probing. */
int venus_xm_shape(unsigned profile, const uint8_t *p, size_t bytes)
{
    if (!p || bytes != 24 || (profile != 1 && profile != 2))
        return 0;
    const uint32_t property = profile == 1 ? 59 : 60;
    return word(p) == 32778 && word(p+4) == 1 && word(p+8) == 0x50 &&
           word(p+12) == property && word(p+20) == 0;
}

/* Complete serialized callback entry times in monotonic ns from zero state.
 * Bits i and 32+i mark source branches reaching the read helper at index i.
 * Neither implies transmission, successful completion or fresh data. */
int64_t venus_xm_attempts(const uint64_t *time, size_t count)
{
    if (!time || !count || count > 31)
        return -1;
    uint64_t previous = 0, attempt = 0, mask = 0;
    const uint64_t gap = UINT64_C(5000000000);
    for (size_t i = 0; i < count; ++i) {
        uint64_t now = time[i];
        if (now > INT64_MAX || now < previous)
            return -1;
        if (now - previous >= gap)
            mask |= UINT64_C(1) << i;
        if (now - attempt >= gap) {
            mask |= UINT64_C(1) << (32+i);
            attempt = now;
        }
        previous = now;
    }
    return (int64_t)mask;
}
