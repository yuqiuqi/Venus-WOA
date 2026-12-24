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
    for (size_t i = 0; i < sizeof(rows) / sizeof(rows[0]); ++i) {
        r = rows + i;
        int64_t actual = venus_battery_sample(r->events, r->count, r->delay, r->frame, r->size);
        if (actual != r->want)
            return r->want < 0 ? 3 : 4;
    }
    return 0;
}
