#include "extent.h"

int venus_display_extent(const struct mode *mode, uint64_t base, venus_span query)
{
    struct layout layout;
    if (!mode || !venus_layout(*mode, &layout) || base != 0xe2a00000 ||
        mode->scanline != 1440 || layout.red != 2 || mode->capacity != layout.span)
        return -1;

    const venus_span reserved = {base, 36u << 20};
    int coverage = venus_coverage(query, &reserved, 1);
    if (coverage < 0)
        return -1;

    const venus_span frame = {base, layout.span};
    const venus_span padding = {base + layout.span, (35u << 20) - layout.span};
    const venus_span refresh = {base + (35u << 20), 1u << 20};
    int mask = (coverage & 1) ? 8 : 0;
    if (venus_coverage(query, &frame, 1) & 2)
        mask |= 1;
    if (venus_coverage(query, &padding, 1) & 2)
        mask |= 2;
    if (venus_coverage(query, &refresh, 1) & 2)
        mask |= 4;
    return mask;
}
