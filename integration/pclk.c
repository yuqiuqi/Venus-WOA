#include "pclk.h"
#include "../tools/panel.h"

int venus_pclk(const uint32_t *row, size_t count)
{
    if (!row || count != 5)
        return -1;
    const uint32_t profile = row[0], hz = row[1];
    if (profile < 1 || profile > 3 || (profile == 1 && hz == 90) ||
        (hz != 60 && hz != 90 && hz != 120))
        return -1;

    const uint32_t fields[] = {1440, 3200, 720, 50, 2, 8, 4, hz, 1360000000};
    const int64_t us = venus_panel_us(fields, 9);
    if (us <= 0 || us != row[2])
        return -1;

    /* Two slices at 5816 bits each across four lanes. The product
     * before division stays below 10^13 for the three allowed rates. */
    const uint64_t minimum = UINT64_C(2908) * 3200 * hz;
    const uint64_t lane = minimum * (1000000 / hz) / (uint64_t)us;
    const uint64_t mode = lane * 4 / 30 / 1000;
    const uint64_t override_hz = fields[8];
    const uint64_t ctrl = override_hz * 4 / 24;
    return mode == row[3] && ctrl == row[4] ? 1 : -1;
}
