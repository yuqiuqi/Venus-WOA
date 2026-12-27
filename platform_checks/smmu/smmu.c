/* Passive A09 comparison for two selected resource shapes. */
#include <stddef.h>
#include <stdint.h>

static uint32_t le(const uint8_t *p)
{
    return (uint32_t)p[0] | ((uint32_t)p[1] << 8) |
           ((uint32_t)p[2] << 16) | ((uint32_t)p[3] << 24);
}

static uint32_t be(const uint8_t *p)
{
    return (uint32_t)p[3] | ((uint32_t)p[2] << 8) |
           ((uint32_t)p[1] << 16) | ((uint32_t)p[0] << 24);
}

/* Caller verifies DT identity, GIC parent and two global entries, and DSDT
 * device identity. This profile requires strictly increasing interrupt IDs.
 * -1 invalid profile, -2 no context number match. Otherwise return the DT
 * position after globals plus 256 for trigger disagreement. */
int venus_smmu_position(const uint8_t *dt, size_t n, const uint8_t *raw,
                        size_t m, size_t index)
{
    int apps = n == 1176 && m == 653;
    if (!dt || !raw || (!apps && !(n == 144 && m == 104)))
        return -1;
    size_t count = (m - 14) / 9;
    if (index >= count || le(raw) != 0x01000986 ||
        le(raw+4) != (apps ? 0x15000000u : 0x03da0000u) ||
        le(raw+8) != (apps ? 0x100000u : 0x20000u) ||
        raw[m-2] != 0x79 || raw[m-1] != 0)
        return -1;

    uint32_t previous = 0, target = 0, trigger = 0;
    for (size_t i = 0; i < count; ++i) {
        const uint8_t *p = raw + 12 + i*9;
        uint32_t line = le(p+5);
        if (p[0] != 0x89 || p[1] != 6 || p[2] || p[4] != 1 ||
            (p[3] != 1 && p[3] != 3) || line < 32 || line > 1019 || line <= previous)
            return -1;
        previous = line;
        if (i == index) {
            target = line;
            trigger = p[3] == 3 ? 1u : 4u;
        }
    }

    int result = -2;
    previous = 0;
    for (size_t i = 0; i < n/12; ++i) {
        const uint8_t *p = dt + i*12;
        uint32_t spi = be(p+4), mode = be(p+8);
        if (be(p) != 0 || spi > 987 || (mode != 1 && mode != 4) || spi+32 <= previous)
            return -1;
        previous = spi + 32;
        if (i >= 2 && previous == target)
            result = (int)i - 2 + (mode == trigger ? 0 : 256);
    }
    return result;
}
