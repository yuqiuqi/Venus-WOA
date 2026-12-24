/* Pure arithmetic on copied GOP fields. No pointers into display memory. */
#ifndef VENUS_LAYOUT_H
#define VENUS_LAYOUT_H
#include <stdint.h>

struct mode {
    uint32_t width, height, scanline, format;
    uint64_t capacity;
};

struct layout {
    uint64_t pitch, span;
    uint32_t red; /* Red byte offset within a pixel. */
};

/* Accept only the linked portrait dimensions and the two fixed GOP formats.
 * The fixed height bounds the largest product to less than 2^46.
 * The caller must independently establish buffer provenance and ownership. */
static inline int venus_layout(struct mode m, struct layout *out)
{
    if (!out || m.width != 1440 || m.height != 3200 ||
        m.scanline < m.width || m.format > 1)
        return 0;
    uint64_t pitch = (uint64_t)m.scanline * 4;
    uint64_t span = pitch * m.height;
    if (span > m.capacity)
        return 0;
    out->pitch = pitch;
    out->span = span;
    out->red = m.format == 0 ? 0 : 2;
    return 1;
}
#endif
