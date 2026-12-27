#include <stdint.h>

/* Passive comparison of supplied values only. No table or I/O access.
 * Flags 1 and 2 report updater range differences. Flag 4 reports an
 * arithmetic mismatch independent of those ranges. */
int venus_hrv_compare(uint32_t tier, uint32_t jtag, uint32_t family, uint32_t revision)
{
    if (family > 65535)
        return -1;
    unsigned flags = 0;
    if (tier > 255)
        flags |= 1;
    if (jtag > 0xfffff)
        flags |= 2;

    uint32_t value = (tier & 15) | ((jtag >> 28) << 4);
    if (family == 105)
        value |= 0x1800;
    if (revision != value)
        flags |= 4;
    return (int)flags;
}
