#include <stddef.h>
#include <stdint.h>

int venus_tag_history(uint32_t, uint32_t, const uint32_t *, size_t);

static uint32_t word(const uint8_t *p)
{
    return (uint32_t)p[0] | ((uint32_t)p[1] << 8) |
           ((uint32_t)p[2] << 16) | ((uint32_t)p[3] << 24);
}

/* Compare one detached reply to the endpoint of an independent trace.
 * Inputs must be readable for the specified lengths. The caller owns
 * correlation and ordering. A match cannot establish continuity. */
int venus_presence(const uint32_t *t, size_t count, const uint8_t *p, size_t size)
{
    if (!t || !p || count < 10 || count > 16 || size != 24)
        return -1;
    if ((t[0] != 1 && t[0] != 2) || t[1] != 1 || t[2] != 1 ||
        !t[3] || t[3] != t[4] || t[5] >= 1000)
        return -1;
    if (word(p) != 32778 || word(p+4) != 1 || word(p+8) != 48 ||
        word(p+12) != 2 || word(p+20) != 0)
        return -1;
    uint32_t present = word(p+16);
    int state = venus_tag_history(t[6], t[7], t+8, count-8);
    if (state < 0 || state > 2)
        return -1;
    if (present != (uint32_t)(state != 2))
        return -1;
    return state;
}
