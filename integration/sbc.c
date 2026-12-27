#include "sbc.h"

static int single(unsigned x)
{
    return x && !(x & (x - 1));
}

int venus_sbc(const uint8_t *p, size_t n, unsigned pool)
{
    if (!p || n != 4)
        return -1;
    unsigned f = p[0] >> 4, mode = p[0] & 15;
    unsigned b = p[1] >> 4, s = p[1] & 12;
    if (!single(f) || !single(mode) || !single(b) || !single(s) || !single(p[1] & 3))
        return -1;
    if (p[2] < 2 || p[3] > 250 || pool < p[2] || pool > p[3])
        return -1;

    unsigned bands = s == 8 ? 4 : 8;
    if (pool > bands * (mode >= 4 ? 16 : 32))
        return -1;
    unsigned blocks = b == 8 ? 4 : b == 4 ? 8 : b == 2 ? 12 : 16;
    unsigned hz = f == 8 ? 16000 : f == 4 ? 32000 : f == 2 ? 44100 : 48000;
    unsigned mono = mode == 8;
    unsigned bits = pool * blocks * (mode == 4 ? 2 : 1);
    if (mode == 1)
        bits += bands;
    unsigned bytes = 4 + (mono ? bands / 2 : bands) + (bits + 7) / 8;
    /* Compare without rounding. Even a loose 1013-byte upper bound
     * keeps the numerator below 389 million on 32-bit unsigned targets. */
    unsigned rate = bytes * 8 * hz;
    if (rate > (mono ? 320000u : 512000u) * blocks * bands)
        return -1;
    return (int)bytes;
}
