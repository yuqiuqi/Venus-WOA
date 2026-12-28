#include <stddef.h>
#include <stdint.h>

static unsigned word(const uint8_t *p)
{
    return p[0] + 256u * p[1];
}

/* Exact detached reference descriptor, without the resource end tag.
 * Require stable readable spans and an independently established UID.
 * Return the matching PM01 pin or -1. No interrupt translation. */
int venus_thermal_pin(const char *hid, size_t length, uint32_t uid,
                      const uint8_t *p, size_t bytes)
{
    if (!hid || length != 8 || uid != 0 || !p || bytes != 35)
        return -1;
    for (unsigned i = 0; i < 7; ++i)
        if (hid[i] != "QCOM1AC"[i])
            return -1;
    unsigned slot = 0;
    while (slot < 4 && hid[7] != "89AB"[slot])
        ++slot;
    if (slot == 4)
        return -1;

    if (p[0] != 0x8c || word(p+1) != 32 || p[3] != 1 || p[4] != 0 ||
        word(p+5) != 1 || word(p+7) != (slot ? 9u : 1u) || p[9] != 1 ||
        word(p+10) || word(p+12) || word(p+14) != 23 || p[16] ||
        word(p+17) != 25 || word(p+19) != 35 || word(p+21))
        return -1;
    for (unsigned i = 0; i < sizeof "\\_SB.PM01"; ++i)
        if (p[25+i] != (uint8_t)"\\_SB.PM01"[i])
            return -1;
    unsigned pin = word(p+23);
    if (pin != 192 + 64 * slot)
        return -1;
    return (int)pin;
}
