#include "battery.h"

/* One complete synthetic history, readable spans and aligned millisecond
 * timestamps after the initial router label. Return a structural mask only.
 * The caller must independently exclude old traffic from outside this span. */
int venus_battery_history(const uint8_t *events, size_t count,
                          const uint64_t *times, size_t stamps,
                          const uint8_t *frames, size_t bytes)
{
    if (!events || !times || !frames || (count != 3 && count != 5))
        return -1;
    if (stamps != count - 1 || bytes != 24 * (stamps / 2))
        return -1;

    int seen = 0;
    for (size_t i = 0; i < stamps; i += 2) {
        uint8_t labels[] = {events[0], events[i+1], events[i+2]};
        if ((i && times[i] < times[i-1]) || times[i+1] < times[i])
            return -1;
        if (venus_battery_sample(labels, 3, times[i+1] - times[i],
                                 frames + 24 * (i / 2), 24) < 0)
            return -1;
        int bit = labels[1] == VENUS_CAPACITY_PENDING ? 1 : 2;
        if (seen & bit)
            return -1;
        seen |= bit;
    }
    return seen;
}
