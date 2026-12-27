/* Compare a detached client snapshot to interrupt number membership only.
 * Per instance, both active directions must belong to one engine. The caller
 * supplies the matching engine mask. No allocations, IRQ numbers or I/O. */
#include <stdint.h>

int venus_gpi_observation(unsigned profile, unsigned direction,
                          uint32_t tx, uint32_t rx, uint32_t same)
{
    if (profile < 1 || profile > 3 || direction > 1)
        return -1;
    uint32_t pool = profile == 3 ? 0xffu : 0x7eu;
    uint32_t seen = profile == 3 ? 0x20u : 0x18u;
    uint32_t busy = tx | rx;
    if ((busy & ~pool) || (same & ~busy) || (same & (same - 1u)))
        return -1;
    if (same & (direction ? rx : tx))
        return 3;
    uint32_t choices = same ? same : (pool & ~busy);
    if (!choices)
        return 2;
    uint32_t first = choices & (0u - choices);
    return (first & seen) != 0;
}
