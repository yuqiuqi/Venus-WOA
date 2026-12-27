/* Detached Windows ARM64 layout profile. No coordinates or satellite IDs read. */
#include <stddef.h>
#include <stdint.h>

static uint32_t le(const uint8_t *p)
{
    return p[0] | ((uint32_t)p[1] << 8) | ((uint32_t)p[2] << 16) | ((uint32_t)p[3] << 24);
}

int venus_satellite_used(const uint8_t *p, size_t length, uint32_t version)
{
    if (!p || length != 2064 || !version)
        return -1;
    if (le(p) != 2064 || le(p+4) != version)
        return -1;
    uint32_t count = le(p+8);
    if (count > 64)
        return -1;
    int used = 0;
    for (uint32_t i=0; i<count; ++i)
        used += le(p+20+32*i) != 0;
    return used;
}
