/* Offline numeric comparison only. This does not authorize any GPIO use. */
#include <stddef.h>
#include <stdint.h>

static unsigned word(const uint8_t *p)
{
    return p[0] | ((unsigned)p[1] << 8);
}

int venus_gpio_domain(const uint8_t *p, size_t n)
{
    static const uint8_t controller[] = "\\_SB.GIO0";
    if (!p || (n != 35 && n != 36))
        return -1;
    if (p[0] != 140 || word(p+1) != n-3 || p[3] != 1 || p[4] > 1 || word(p+5) != 1)
        return -1;
    /* Bytes 7 through 13 are outside this identity projection. */
    if (word(p+14) != 23 || word(p+17) != 25 || word(p+19) != 35 || word(p+21) != n-35)
        return -1;
    for (size_t i = 0; i < sizeof controller; ++i)
        if (p[25+i] != controller[i])
            return -1;
    unsigned profile = p[4];
    if (n == 36) {
        if (profile != 1 || p[16] > 3 || p[35] != 1)
            return -1;
        profile = 2u + p[16];
    } else if (p[16] != 0) {
        return -1;
    }
    const unsigned pin = word(p+23);
    unsigned category = 0;
    if (pin >= 204)
        category = 3;
    else if (pin == 203)
        category = 2;
    else if (pin >= 52 && pin <= 59)
        category = 1;
    return (int)((profile << 2) | category);
}
