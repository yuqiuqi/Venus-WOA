/* Fixed-profile observations only. Never follow lengths or offsets from input. */
#include <stddef.h>
#include <stdint.h>

static uint32_t half(const uint8_t *p)
{
    return p[0] | ((uint32_t)p[1] << 8);
}

static uint32_t word(const uint8_t *p)
{
    return half(p) | (half(p + 2) << 16);
}

static const char gpio_path[10] = "\\_SB.GIO0";
static const char bus_path[10] = "\\_SB.IC14";

static int source(const uint8_t *p, const char *path)
{
    for (size_t i = 0; i < 10; ++i)
        if (p[i] != (uint8_t)path[i])
            return 0;
    return 1;
}

static int gpio(const uint8_t *p, int shared)
{
    return p[0] == 0x8c && half(p + 1) == (shared ? 33U : 32U) &&
           p[3] == 1 && p[4] == 1 && half(p + 5) == 1 &&
           half(p + 7) == (shared ? 8U : 0U) && p[9] == (shared ? 3 : 1) &&
           word(p + 10) == 0 && half(p + 14) == 23 && p[16] == 0 &&
           half(p + 17) == 25 && half(p + 19) == 35 &&
           half(p + 21) == (uint32_t)shared && half(p + 23) == (shared ? 38U : 26U) &&
           source(p + 25, gpio_path) && (!shared || p[35] == 1);
}

int venus_accessory_diff(const uint8_t *b, size_t nb, const uint8_t *s, size_t ns)
{
    if (!b || !s || nb != 23 || ns != 101)
        return -1;
    int diff = 0;
    if (b[0] != 0x86 || half(b + 1) != 9 || b[3] != 1 ||
        word(b + 4) != 0xa94000 || word(b + 8) != 0x4000)
        diff |= 1;
    if (b[12] != 0x89 || half(b + 13) != 6 || b[15] != 1 ||
        b[16] != 1 || word(b + 17) != 390)
        diff |= 2;
    if (s[0] != 0x8e || half(s + 1) != 25 || s[3] != 1 || s[4] != 0 ||
        s[5] != 1 || s[6] != 2 || half(s + 7) != 0 || s[9] != 1 ||
        half(s + 10) != 6 || word(s + 12) != 100000 || half(s + 16) != 0x42 ||
        !source(s + 18, bus_path))
        diff |= 4;
    if (!gpio(s + 28, 1))
        diff |= 8;
    if (!gpio(s + 64, 0))
        diff |= 16;
    if (half(b + 21) != 0x79 || half(s + 99) != 0x79)
        diff |= 32;
    return diff;
}
