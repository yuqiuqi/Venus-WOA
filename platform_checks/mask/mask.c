/* Passive comparison of a detached Windows ACPI V1 completion. Caller
 * independently verifies PM01, GPIO controller UUID, revision 0, function 0
 * and the readable capacity. No transport, AML or Windows calls. */
#include <stddef.h>
#include <stdint.h>

static uint32_t word(const uint8_t *p)
{
    return (uint32_t)p[0] | ((uint32_t)p[1] << 8) |
           ((uint32_t)p[2] << 16) | ((uint32_t)p[3] << 24);
}

/* -1 for rejected completion or shape, 0 for a different byte, 1 for 0x03.
 * The one-byte buffer occupies a four-byte union. Ignore spare storage. */
int venus_pm01_support(const uint8_t *p, size_t capacity, uint32_t status, uint64_t information)
{
    if (!p || status != 0 || information != 20 || capacity < 20)
        return -1;
    if (word(p) != UINT32_C(0x426f6541) || word(p+4) != 20 || word(p+8) != 1)
        return -1;
    if (word(p+12) != UINT32_C(0x00010002))
        return -1;
    return p[16] == 3;
}
