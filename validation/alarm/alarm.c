#include <stdint.h>

/* Detached hypotheses only. The caller supplies normalized logical stages
 * and independently decoded current lower and next-stage boundaries in mC.
 * Return possible origins, never a temperature or protection decision. */
int venus_alarm_origins(int32_t seen, int32_t adc, int32_t held, int32_t low,
                        uint32_t prior, uint32_t now, int32_t high)
{
    if (prior > 3 || now > 3 ||
        (now ? low <= 0 : low != 0) ||
        (now == 3 ? high != 0 : high <= low) ||
        (now > prior && low > INT32_MAX - 2000))
        return -1;

    int mask = seen == 37000 ? 1 : 0;
    if (seen == adc)
        mask |= 2; /* upstream processed sample */

    if (low && adc < low) {
        if (seen == low)
            mask |= 4; /* MiCode stage replacement */
    } else if (seen == adc) {
        mask |= 8; /* MiCode unchanged sample */
    }

    if (prior == now && seen == held)
        mask |= 16;
    if (prior < now && seen == low + 2000)
        mask |= 32;
    if (prior > now && seen == high - 2000)
        mask |= 64;

    return mask;
}
