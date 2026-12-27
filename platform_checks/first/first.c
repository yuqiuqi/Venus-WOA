/* A11. Detached ACPI0011 observations, one first IRQ per resource.
 * Caller verifies UUIDs, PM01 scope, Edge ActiveBoth and capture provenance.
 * Words 0..25 use buttons.h, then ASCII PM01 as a big-endian integer,
 * revision, support mask, two high overrides and three first levels in
 * resource order. Return -1 for non-reference inputs. Mismatch bits in
 * order: power, volume up, volume down. No device or firmware access. */
#include "buttons.h"

int venus_active_both(unsigned, unsigned, unsigned, const uint64_t *, size_t);

int venus_first_irq(const uint64_t *v, size_t n)
{
    if (!v || n != 34 || venus_button_diff(v, 26) != 0)
        return -1;
    if (v[26] != 0x504d3031 || v[27] != 0 || v[28] != 3)
        return -1;
    if (!((v[29] == 7 && v[30] == 6) || (v[29] == 6 && v[30] == 7)))
        return -1;
    int diff = 0;
    for (unsigned i=0; i<3; ++i) {
        if (v[31+i] > 1)
            return -1;
        unsigned pin = (unsigned)v[20+2*i];
        int high = venus_active_both((unsigned)v[27], (unsigned)v[28], pin, v+29, 2);
        if (high < 0)
            return -1;
        if (v[31+i] != (unsigned)high)
            diff |= pin == 7 ? 1 : pin == 198 ? 2 : 4;
    }
    return diff;
}
