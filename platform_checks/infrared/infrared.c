#include <stdint.h>

/* Offline comparison only. Mask and index use the same ascending snapshot
 * order. The index is not a hardware selector or a compact runtime index. */
int venus_ir_observation(uint32_t mask, uint32_t factor,
                         uint32_t index, uint32_t divider)
{
    static const uint32_t rates[11] = {
        7372800, 14745600, 19200000, 29491200, 32000000, 48000000,
        64000000, 75000000, 80000000, 96000000, 100000000
    };
    if (!mask || mask > 2047 || !factor || factor > 2 ||
        index >= 11 || !divider || divider > 53)
        return -1;

    uint32_t target = 1920000u * factor;
    uint32_t highest = 0;
    int verdict = -2;
    for (uint32_t i = 0; i < 11; ++i) {
        if ((mask & (1u << i)) == 0)
            continue;
        uint32_t rate = rates[i];
        uint32_t d = (rate + target - 1) / target;
        uint32_t score = rate / d;
        if (score > highest) {
            highest = score;
            verdict = (i == index && d == divider) ? (rate == target * d) : -2;
        }
    }
    return verdict;
}
