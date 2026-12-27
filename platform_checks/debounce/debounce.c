/* A11. Compare an isolated synthetic Linux volume-up observation. The
 * caller verifies the PM8350 GPIO provider, wake-enabled EV_KEY, software
 * fallback and one IRQ followed by one worker with no intervening IRQ.
 * 1 means agreement, 0 mismatch, -1 malformed. No events are emitted. */
#include <stdint.h>
#include <stddef.h>

int venus_volume_trace(const uint32_t *p, size_t n)
{
    if (!p || n != 7)
        return -1;
    /* Profile 1 Aloha Android, 2 stock-derived. Timing is in kernel ticks. */
    if (p[0] < 1 || p[0] > 2 ||
        (p[1] != 100 && p[1] != 250 && p[1] != 300 && p[1] != 1000))
        return -1;
    /* Suspended flag, logical GPIO sample (2 for read failure), requested
     * delay, immediate press call flag and worker key argument (2 absent). */
    if (p[2] > 1 || p[3] > 2 || p[5] > 1 || p[6] > 2)
        return -1;
    uint32_t ms = p[0] == 1 ? 15 : 32;
    uint32_t ticks = (ms * p[1] + 999) / 1000;
    return p[4] == ticks && p[5] == p[2] && p[6] == p[3];
}
