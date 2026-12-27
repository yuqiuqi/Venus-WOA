/* P01 detached inbound shape only. The caller independently establishes
 * the profile, field, direction, lifetime and correlation of one reply.
 * The span must be readable. No model text or measurement is returned. */
#include <stddef.h>
#include <stdint.h>

static uint32_t read_word(const uint8_t *p)
{
    return (uint32_t)p[0] | (uint32_t)p[1] << 8 |
           (uint32_t)p[2] << 16 | (uint32_t)p[3] << 24;
}

int venus_battery_shape(unsigned profile, unsigned field, const uint8_t *p, size_t size)
{
    if (!p || (profile != 1 && profile != 2) || field < 1 || field > 5)
        return -1;
    if (size != (field == 3 ? 144u : 24u))
        return -1;
    unsigned property = (profile == 1 ? 16u : 15u) + field;
    if (read_word(p) != 32778 || read_word(p+4) != 1 ||
        read_word(p+8) != 48 || read_word(p+12) != property)
        return -1;
    if (field != 3)
        return read_word(p+20) == 0 ? 0 : -1;

    /* Conservative local string policy. No decoding or identifier output. */
    if (!p[16])
        return -1;
    int ended = 0;
    for (size_t i = 17; i < size; ++i) {
        if (!p[i])
            ended = 1;
        else if (ended)
            return -1;
    }
    return ended ? 1 : -1;
}
