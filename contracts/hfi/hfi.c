#include <stddef.h>
#include <stdint.h>

static uint32_t word(const uint8_t *b)
{
    return (uint32_t)b[0] | ((uint32_t)b[1] << 8) |
           ((uint32_t)b[2] << 16) | ((uint32_t)b[3] << 24);
}

/* One synthetic little-endian SYS_INIT_DONE with only CODEC_SUPPORTED.
 * Zero means exact agreement with the selected default set, never readiness. */
int venus_hfi_compare(const uint8_t *p, size_t size)
{
    if (!p || size != 28)
        return -1;
    if (word(p) != 28 || word(p + 4) != 0x20001)
        return -2;
    if (word(p + 8) != 0)
        return -3;
    if (word(p + 12) != 1 || word(p + 16) != 0x1009)
        return -4;

    const uint32_t dec = word(p + 20), enc = word(p + 24);
    const uint32_t encode = 0x2002, decode = encode | 0x4010;
    if ((dec & ~decode) || (enc & ~encode))
        return -5;
    if (dec != decode)
        return -6;
    if (enc != encode)
        return -7;
    return 0;
}
