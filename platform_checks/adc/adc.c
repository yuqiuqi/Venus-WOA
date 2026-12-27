#include <stdint.h>
#include <stddef.h>

static unsigned word(const uint8_t *p)
{
    return p[0] + 256u * p[1];
}

static int same(const uint8_t *p, unsigned flags)
{
    static const char path[] = "\\_SB.SPMI";
    if (p[0] != 142 || word(p+1) != 19 || p[3] != 1 || p[4] != 0 ||
        p[5] != 0xc1 || p[6] != 2 || word(p+7) != flags ||
        p[9] != 1 || word(p+10) != 0)
        return 0;
    for (size_t i = 0; i < sizeof path; ++i)
        if (p[i+12] != (uint8_t)path[i])
            return 0;
    return 1;
}

/* Exactly the two detached serial descriptors, excluding GPIO and end tag.
 * The caller provides a readable span. Zero means reference equality only. */
int venus_adc_pair(const uint8_t *data, size_t length)
{
    if (!data || length != 44)
        return -1;
    return same(data, 12544) && same(data + 22, 13312) ? 0 : -1;
}
