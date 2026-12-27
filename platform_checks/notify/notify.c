/* Two ordered snapshots for one known tag. No device requests or callbacks.
 * Six words: two tags, two online indicators, two power states.
 * Optional five: registration tag, allowed flags, low, high, observed capacity.
 * All capacities must already have a common scale. A negative result or bit
 * 64 leaves evidence unresolved and must never authorize suppressing events. */
#include <stddef.h>
#include <stdint.h>

static int invalid_state(uint32_t state)
{
    return state > 15 || ((state & 2u) && (state & 5u));
}

int venus_notify_delta(const uint32_t *v, size_t count)
{
    if (!v || (count != 6 && count != 11))
        return -1;
    if (!v[0] || v[0] != v[1] || v[2] > 1 || v[3] > 1 ||
        invalid_state(v[4]) || invalid_state(v[5]))
        return -1;

    uint32_t changed = v[4] ^ v[5];
    int bits = v[2] != v[3];
    if (changed & 6u)
        bits |= 2;
    if (changed & v[5] & 8u)
        bits |= 4;
    if (changed & 1u)
        bits |= 8;
    if (count == 6)
        return bits;

    if (v[6] != v[1] || !v[7] || v[7] > 15 || v[8] > v[9] ||
        v[9] == UINT32_MAX || v[10] == UINT32_MAX)
        return bits | 64;
    if (v[5] & ~v[7])
        bits |= 16;
    if (v[10] < v[8] || v[10] > v[9])
        bits |= 32;
    return bits;
}
