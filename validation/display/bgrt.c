#include "bgrt.h"

static uint32_t word(const uint8_t *p)
{
    return (uint32_t)p[0] | (uint32_t)p[1] << 8 |
           (uint32_t)p[2] << 16 | (uint32_t)p[3] << 24;
}

int venus_bgrt(const uint8_t *t, size_t n, const uint8_t *b, size_t m, venus_span image)
{
    static const struct mode portrait = {1440, 3200, 1440, 1, 18432000};
    if (!t || !b || n != 56 || m != 54)
        return -1;
    unsigned sum = 0;
    for (size_t i = 0; i < 56; ++i)
        sum += t[i];
    if ((sum & 255u) || word(t) != 0x54524742u || word(t+4) != 56 || t[8] != 1 ||
        t[36] != 1 || t[37] || t[38] > 1 || t[39])
        return -1;
    uint64_t address = word(t+40) | ((uint64_t)word(t+44) << 32);
    if (!address || address != image.base)
        return -1;

    /* Only the selected Mu encoder's newly allocated BGR24 header. */
    if (b[0] != 'B' || b[1] != 'M' || word(b+6) || word(b+10) != 54 ||
        word(b+14) != 40 || word(b+26) != 0x00180001u || word(b+30))
        return -1;
    for (size_t i = 38; i < 54; ++i)
        if (b[i]) return -1;
    uint32_t w = word(b+18), h = word(b+22);
    if (!w || !h || w > 576 || h > 1280 ||
        word(t+48) != (portrait.width - w)/2 ||
        word(t+52) != (portrait.height - h)/2)
        return -1;
    uint32_t pixels = ((3*w + 3u) & ~3u) * h;
    if (word(b+34) != pixels || word(b+2) != pixels + 54u || image.length != pixels + 54u)
        return -1;

    int mask = venus_display_extent(&portrait, 0xe2a00000u, image);
    if (mask < 0) return -1;
    return mask | (t[38] ? 16 : 0);
}
