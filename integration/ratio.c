#include "ratio.h"
#include "requirements.h"

static uint32_t scalar(const uint8_t *p)
{
    return (uint32_t)p[16] | (uint32_t)p[17] << 8 |
           (uint32_t)p[18] << 16 | (uint32_t)p[19] << 24;
}

int venus_ratio(unsigned profile, const uint32_t *v, size_t count,
                const uint8_t *frames, size_t bytes)
{
    if (!v || count != 5 || !frames || bytes != 48)
        return -1;
    if (!v[0] || v[0] != v[1] || v[2] != 1 ||
        !v[3] || v[3] == UINT32_MAX || !v[4] || v[4] == UINT32_MAX)
        return -1;
    if (venus_battery_shape(profile, 1, frames, 24) != 0 ||
        venus_battery_shape(profile, 2, frames + 24, 24) != 0)
        return -1;

    uint32_t design = scalar(frames), full = scalar(frames + 24);
    if (!design || design > INT32_MAX || !full || full > INT32_MAX)
        return -1;
    /* Product below 2^63. Keep even unrepresentable predictions wide. */
    uint64_t numerator = (uint64_t)full * v[3];
    uint64_t lower = numerator / design;
    uint32_t remainder = (uint32_t)(numerator % design);
    uint64_t nearest = lower + (2u * remainder >= design);
    int floor_match = lower == v[4];
    return (floor_match && !remainder) | (floor_match << 1) | ((nearest == v[4]) << 2);
}
