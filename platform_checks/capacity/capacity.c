#include "battery.h"

/* Same readable spans and isolated trace preconditions as venus_battery_sample.
 * Offline display comparison only. -1 rejects input, -2 means rounding differs.
 * Agreement does not identify firmware, authenticate a sample or prove freshness. */
int venus_capacity_consensus(const uint8_t *events, size_t count, uint64_t delay_ms,
                             const uint8_t *frame, size_t size)
{
    if (!events || count != 3 || events[1] != VENUS_CAPACITY_PENDING)
        return -1;
    int64_t raw = venus_battery_sample(events, count, delay_ms, frame, size);
    if (raw < 0 || raw > 10000)
        return -1;
    int whole = (int)(raw / 100);
    int nearest = (int)((raw + 50) / 100);
    return whole == nearest ? whole : -2;
}
