/* Six writable windows, five exclusive rising interrupts and an end tag.
 * Readable detached template only. No allocation, registration or device I/O. */
#include <stddef.h>
#include <stdint.h>

static uint32_t word(const uint8_t *p)
{
    return (uint32_t)p[0] | (uint32_t)p[1] << 8 |
           (uint32_t)p[2] << 16 | (uint32_t)p[3] << 24;
}

int venus_camp_compare(const uint8_t *p, size_t size)
{
    /* DT order for this comparison: CCI0, CCI1, CPAS top, CDM0. */
    static const uint32_t bases[] = {0xac4f000, 0xac50000, 0xac40000, 0xac4d000};
    static const uint32_t ids[] = {492, 303, 491, 493};
    if (!p || size != 119 || p[117] != 0x79 || p[118])
        return -1;

    int mask = 0;
    for (unsigned i = 0; i < 6; ++i) {
        const uint8_t *d = p + 12*i;
        uint32_t a = word(d+4), n = word(d+8);
        uint64_t end = (uint64_t)a + n;
        if (word(d) != 0x01000986 || !n || end > (UINT64_C(1) << 32))
            return -1;
        for (unsigned j = 0; j < i; ++j) {
            const uint8_t *other = p + 12*j;
            uint64_t b = word(other+4);
            if (a < b + word(other+8) && b < end)
                return -1;
        }
        for (unsigned k = 0; k < 4; ++k) {
            if (a == bases[k] && n == 4096)
                mask |= 1 << k;
            else if (a < bases[k] + 4096 && bases[k] < end)
                mask |= 16 << k;
        }
    }
    for (unsigned i = 0; i < 5; ++i) {
        const uint8_t *d = p + 72 + 9*i;
        uint32_t irq = word(d+5);
        if (word(d) != 0x03000689 || d[4] != 1 || irq < 32 || irq > 1019)
            return -1;
        for (unsigned j = 0; j < i; ++j)
            if (word(p+77+9*j) == irq)
                return -1;
        for (unsigned k = 0; k < 4; ++k)
            if (irq == ids[k])
                mask |= 256 << k;
    }
    return mask;
}
