#include <stddef.h>
#include <stdint.h>

static uint32_t cell(const uint8_t *p)
{
    return ((uint32_t)p[0] << 24) | ((uint32_t)p[1] << 16) |
           ((uint32_t)p[2] << 8) | p[3];
}

/* One normalized resource record. The caller verifies compatible strings,
 * parent identities and cell counts before constructing the pair. */
static int endpoint(const uint8_t *p, uint32_t tlmm)
{
    if (cell(p) != 0xa80000 || cell(p+4) != 0x4000 || cell(p+8) != 0 ||
        cell(p+12) != 353 || cell(p+16) != 4 || cell(p+24) != tlmm ||
        cell(p+32) != 0 || cell(p+36) != tlmm || cell(p+44) != 8)
        return -1;
    uint32_t address = cell(p+20), reset = cell(p+28), irq = cell(p+40);
    if (address == 0x40 && reset == 15 && irq == 44)
        return 0;
    if (address == 0x42 && reset == 42 && irq == 116)
        return 1;
    return -1;
}

/* Return the record index of address 0x40, or -1 on any mismatch.
 * This does not select a physical speaker or an operating mode. */
int venus_amp_pair(const uint8_t *data, size_t size, uint32_t tlmm)
{
    if (!data || size != 96 || !tlmm || tlmm == UINT32_MAX)
        return -1;
    int first = endpoint(data, tlmm);
    int second = endpoint(data+48, tlmm);
    if (first < 0 || second < 0 || first == second)
        return -1;
    return first;
}
