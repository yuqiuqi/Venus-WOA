#include "battery.h"

static uint32_t little_word(const uint8_t *p)
{
    return p[0] | ((uint32_t)p[1] << 8) | ((uint32_t)p[2] << 16) | ((uint32_t)p[3] << 24);
}

int64_t venus_battery_sample(const uint8_t *events, size_t count, uint64_t delay_ms,
                             const uint8_t *frame, size_t size)
{
    if (!events || !frame || count != 3 || size != 24 || delay_ms >= 1000)
        return -1;
    if (events[0] != VENUS_MICODE_ROUTER_UP || events[2] != VENUS_INBOUND)
        return -1;
    uint32_t property;
    switch (events[1]) {
    case VENUS_CAPACITY_PENDING: property = 4; break;
    case VENUS_TEMPERATURE_PENDING: property = 13; break;
    default: return -1;
    }
    if (little_word(frame) != 32778 || little_word(frame + 4) != 1 ||
        little_word(frame + 8) != 48 || little_word(frame + 12) != property ||
        little_word(frame + 20) != 0)
        return -1;
    return little_word(frame + 16);
}
