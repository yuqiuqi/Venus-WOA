#include "drain.h"
#include "requirements.h"

int venus_drain(unsigned profile, const uint32_t *v, size_t count,
                const uint8_t *reply, size_t size)
{
    if (!v || count != 7 || venus_battery_shape(profile, 5, reply, size) != 0)
        return -1;
    if (!v[0] || v[0] != v[1] || v[2] != 2 || v[3] != 0 || v[4] == UINT32_MAX)
        return -1;
    if (v[5] <= 0x80000000u || (v[6] && v[6] <= 0x80000000u))
        return -1;
    uint32_t seconds = (uint32_t)reply[16] | (uint32_t)reply[17] << 8 |
                       (uint32_t)reply[18] << 16 | (uint32_t)reply[19] << 24;
    if (seconds > INT32_MAX)
        return -1;

    uint32_t present = 0u - v[5];
    uint32_t requested = v[6] ? 0u - v[6] : present;
    uint64_t energy = (uint64_t)v[4] * 3600u;
    uint64_t a = energy / present;
    uint64_t b = energy / requested;
    if (a >= UINT32_MAX || b >= UINT32_MAX)
        return -1;
    return (a == seconds) | ((b == seconds) << 1);
}
