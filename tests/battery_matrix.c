#include "../tools/battery.h"
#include <samples.inc>

int main(void)
{
    const struct row *r = rows;
    if (r->want < 0 || venus_battery_sample(r->events, r->count, r->delay, r->frame, r->size) != r->want)
        return 1;
    if (venus_battery_sample(NULL, r->count, r->delay, r->frame, r->size) != -1 ||
        venus_battery_sample(r->events, r->count, r->delay, NULL, r->size) != -1)
        return 2;
    /* Keep valid bytes behind both declared spans to isolate length checks. */
    for (size_t n = 0; n < r->count; ++n)
        if (venus_battery_sample(r->events, n, r->delay, r->frame, r->size) != -1)
            return 5;
    for (size_t n = 0; n < r->size; ++n)
        if (venus_battery_sample(r->events, r->count, r->delay, r->frame, n) != -1)
            return 6;
    for (size_t i = 0; i < sizeof(rows) / sizeof(rows[0]); ++i) {
        r = rows + i;
        int64_t actual = venus_battery_sample(r->events, r->count, r->delay, r->frame, r->size);
        if (actual != r->want)
            return r->want < 0 ? 3 : 4;
    }
    return 0;
}
