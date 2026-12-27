/* Passive comparison only. No AML execution, mapping or interrupt registration. */
#include <stddef.h>
#include <stdint.h>

static uint32_t le32(const uint8_t *p)
{
    return (uint32_t)p[0] | ((uint32_t)p[1] << 8) |
           ((uint32_t)p[2] << 16) | ((uint32_t)p[3] << 24);
}

/* Exact two-pair resource shape. Report differences by position, not by role. */
int venus_ipa_resources(const uint8_t *data, size_t size)
{
    static const uint32_t bases[] = {0x1e00000, 0x1e04000};
    static const uint32_t sizes[] = {0x84000, 0x23000};
    static const uint32_t lines[] = {654 + 32, 432 + 32};
    uint32_t start[2], irq[2];
    uint64_t end[2];
    int mask = 0;
    if (!data || size != 44 || data[42] != 0x79 || data[43] != 0)
        return -1;
    for (unsigned i = 0; i < 2; ++i) {
        const uint8_t *p = data + 21*i;
        if (le32(p) != 0x01000986 || p[12] != 0x89 || p[13] != 6 ||
            p[14] || (p[15] != 1 && p[15] != 3) || p[16] != 1)
            return -1;
        start[i] = le32(p+4);
        uint32_t length = le32(p+8);
        end[i] = (uint64_t)start[i] + length;
        irq[i] = le32(p+17);
        if (!length || end[i] > (UINT64_C(1) << 32) || irq[i] < 32 || irq[i] > 1019)
            return -1;
        if (irq[i] != lines[i])
            mask |= 1 << i;
        if (p[15] & 2)
            mask |= 4 << i;
        if (start[i] != bases[i] || length != sizes[i])
            mask |= 16 << i;
        if (start[i] < bases[0] || end[i] > bases[0] + sizes[0])
            mask |= 64 << i;
    }
    if (irq[0] == irq[1] || (start[0] < end[1] && start[1] < end[0]))
        return -1;
    if (start[1] > bases[1] || end[1] < bases[1] + sizes[1])
        mask |= 256;
    return mask;
}
