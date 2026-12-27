#include "location.h"

int venus_location(const uint8_t *p, size_t n)
{
    if (!p || n != 20 || (p[0] & 127) != 2 || (p[15] & 0xf0))
        return -1;
    unsigned panel = (p[8] >> 3) & 7;
    unsigned shape = (p[9] >> 2) & 15;
    unsigned rotation = (p[14] >> 3) & 15;
    if (panel > 6 || shape > 8 || rotation > 7)
        return -1;
    int delta = p[8] & 1;
    if (!(p[8] & 4))
        delta |= 2;
    if (panel)
        delta |= 4;
    if (shape != 7)
        delta |= 8;
    if (rotation)
        delta |= 16;
    if (p[16] != 255 || p[17] != 255)
        delta |= 32;
    if (p[18] != 255 || p[19] != 255)
        delta |= 64;
    return delta;
}
