#include "panel.h"

int64_t venus_panel_us(const uint32_t *fields, size_t words)
{
    if (!fields || words != 9)
        return -1;
    const uint32_t width = fields[0], height = fields[1];
    const uint32_t sw = fields[2], sh = fields[3], group = fields[4];
    const uint32_t bpp = fields[5], lanes = fields[6], hz = fields[7], clock = fields[8];
    if (!width || width > 65535 || !height || height > 65535 ||
        !sw || !sh || width % sw || height % sh ||
        (group != 1 && group != 2) || (width / sw) % group ||
        bpp != 8 || (lanes != 1 && lanes != 2 && lanes != 4) ||
        !hz || hz > 240 || !clock)
        return -1;

    /* At most 64 bits per pixel including the per-slice term.
     * Even 65535 squared times 64 times 240 fits in uint64_t. */
    const uint64_t line = ((uint64_t)sw * bpp + 56) * (width / sw);
    const uint64_t minimum = (line / lanes) * height * hz;
    if (minimum > clock)
        return -1;
    const uint64_t us = (1000000 / hz) * minimum / clock;
    return us ? (int64_t)us : -1;
}
