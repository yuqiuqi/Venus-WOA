#include "nfc.h"

static unsigned word(const uint8_t *p)
{
    return p[0] | ((unsigned)p[1] << 8);
}

static int source(const uint8_t *p, const char *expected)
{
    for (unsigned i = 0; i < 10; ++i)
        if (p[i] != (uint8_t)expected[i])
            return 0;
    return 1;
}

int venus_nfc_matches(unsigned slot, const uint8_t *p, size_t size)
{
    if (!p || slot > 3 || size != (slot == 0 ? 65u : 37u))
        return 0;
    if (slot == 0) {
        if (p[0] != 0x8e || word(p+1) != 25 || p[3] != 1 || p[4] != 0 ||
            p[5] != 1 || p[6] != 2 || word(p+7) || p[9] != 1 || word(p+10) != 6 ||
            (word(p+12) | ((uint32_t)word(p+14) << 16)) != 400000 ||
            word(p+16) != 40 || !source(p+18, "\\_SB.IC18"))
            return 0;
        p += 28;
    }
    unsigned line = slot == 0 ? 87 : slot == 1 ? 63 : slot == 2 ? 62 : 86;
    return p[0] == 0x8c && word(p+1) == 32 && p[3] == 1 &&
           p[4] == (slot != 0) && word(p+5) == 1 && word(p+7) == 0 &&
           p[9] == 0 && word(p+10) == 0 && word(p+12) == 0 &&
           word(p+14) == 23 && p[16] == 0 && word(p+17) == 25 &&
           word(p+19) == 35 && word(p+21) == 0 && word(p+23) == line &&
           source(p+25, "\\_SB.GIO0") && word(p+35) == 0x79;
}
