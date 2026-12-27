#include "battery.h"

int venus_battery_history(const uint8_t *, size_t, const uint64_t *, size_t,
                          const uint8_t *, size_t);

static uint8_t events[5] = {1, 2, 4, 3, 4};
static uint64_t times[4] = {0, 999, 999, 1998};
static uint8_t frames[48] = {
    10,128,0,0, 1,0,0,0, 48,0,0,0, 4,0,0,0, 17,0,0,0, 0,0,0,0,
    10,128,0,0, 1,0,0,0, 48,0,0,0, 13,0,0,0, 17,0,0,0, 0,0,0,0
};

static int pair(void)
{
    return venus_battery_history(events, 5, times, 4, frames, 48);
}

int main(void)
{
    if (pair() != 3 || venus_battery_history(events, 3, times, 2, frames, 24) != 1)
        return 1;
    /* Same reply accepted separately twice, even if the second is a replay. */
    events[3] = 2;
    frames[36] = 4;
    if (venus_battery_sample(events, 3, 999, frames, 24) != 17 ||
        venus_battery_sample(events, 3, 999, frames+24, 24) != 17 || pair() != -1)
        return 2;
    events[3] = 3;
    frames[36] = 13;
    times[2] = 998;
    times[3] = 999;
    if (pair() != -1)
        return 3;
    times[2] = UINT64_MAX;
    times[3] = 0;
    if (pair() != -1)
        return 4;
    times[2] = 999;
    times[3] = 1999;
    if (pair() != -1)
        return 5;
    times[3] = 1998;
    if (venus_battery_history(NULL,5,times,4,frames,48) != -1 ||
        venus_battery_history(events,5,NULL,4,frames,48) != -1 ||
        venus_battery_history(events,5,times,4,NULL,48) != -1)
        return 6;
    if (venus_battery_history(events,5,times,2,frames,24) != -1)
        return 7;
    for (size_t i = 0; i <= 50; ++i) {
        size_t n = i == 50 ? SIZE_MAX : i;
        if (venus_battery_history(events,n,times,4,frames,48) != (n == 5 ? 3 : -1) ||
            venus_battery_history(events,5,times,n,frames,48) != (n == 4 ? 3 : -1) ||
            venus_battery_history(events,5,times,4,frames,n) != (n == 48 ? 3 : -1))
            return 7;
    }
    for (unsigned bit = 0; bit < 384; ++bit) {
        unsigned byte = bit / 8;
        frames[byte] ^= (uint8_t)(1u << (bit % 8));
        int result = pair();
        frames[byte] ^= (uint8_t)(1u << (bit % 8));
        if (result != (byte % 24 >= 16 && byte % 24 < 20 ? 3 : -1))
            return 8;
    }
    /* Enumerate all label strings over the eight defined symbols.
     * Read octal digits from right to left and add one for each label. */
    for (unsigned order = 0; order < 4; ++order) {
        frames[12] = order & 1 ? 13 : 4;
        frames[36] = order & 2 ? 13 : 4;
        for (unsigned s = 0; s < 32768; ++s) {
            for (unsigned i = 0; i < 5; ++i)
                events[i] = (uint8_t)(1 + ((s >> (3*i)) & 7));
            int match = (order == 1 && s == 031320u) || (order == 2 && s == 032310u);
            if (pair() != (match ? 3 : -1))
                return 9;
        }
    }
    events[0] = 1;
    events[1] = 3;
    events[2] = 4;
    if (venus_battery_history(events,3,times,2,frames,24) != 2)
        return 10;
    events[3] = 2;
    events[4] = 4;
    frames[36] = 4;
    frames[40] = 99;
    static const struct { uint64_t t[4]; int result; } cases[] = {
#include "timing.inc"
    };
    for (size_t j = 0; j < sizeof cases / sizeof cases[0]; ++j)
        if (venus_battery_history(events,5,cases[j].t,4,frames,48) != cases[j].result)
            return 11;
    events[3] = 3;
    frames[36] = 13;
    if (pair() != -1)
        return 12;
    return 0;
}
