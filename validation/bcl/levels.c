#include <stddef.h>
#include <stdint.h>

static uint32_t cell(const uint8_t *p)
{
    return (uint32_t)p[0] << 24 | (uint32_t)p[1] << 16 |
           (uint32_t)p[2] << 8 | p[3];
}

/* Exact detached interrupt-names and interrupts properties for the pinned
 * BCL nodes. Caller verifies tree, SPMI parent, node, reg and SID first.
 * Require stable readable spans. Return peripheral ID or -1 on mismatch.
 * This neither resolves an arbiter index nor yields a Windows interrupt. */
int venus_bcl_ppid(uint32_t sid, const uint8_t *names, size_t chars,
                   const uint8_t *irq, size_t bytes)
{
    static const char expected[] = "bcl-lvl0\0bcl-lvl1\0bcl-lvl2";
    if (!names || !irq || chars != sizeof expected || bytes != 48 ||
        sid < 2 || sid > 3)
        return -1;
    for (size_t i = 0; i < sizeof expected; ++i)
        if (names[i] != (uint8_t)expected[i])
            return -1;
    for (unsigned i = 0; i < 3; ++i) {
        const uint8_t *p = irq + 16*i;
        if (cell(p) != sid || cell(p+4) != 0x47 ||
            cell(p+8) != i || cell(p+12) != 0)
            return -1;
    }
    return (int)((sid << 8) | cell(irq+4));
}
