#include <stdint.h>
#include <stddef.h>

int venus_adc_pair(const uint8_t *, size_t);

static void build(uint8_t *dest, unsigned index)
{
    static const char source[] = "\\_SB.SPMI";
    const uint16_t words[] = {0x3100, 0x3400};
    dest[0] = 0x8e;
    dest[1] = 9 + sizeof source;
    dest[2] = 0;
    dest[3] = 1;
    dest[4] = 0;
    dest[5] = 193;
    dest[6] = 2;
    dest[7] = (uint8_t)words[index];
    dest[8] = (uint8_t)(words[index] >> 8);
    dest[9] = 1;
    dest[10] = dest[11] = 0;
    for (unsigned i = 0; i < sizeof source; ++i)
        dest[12 + i] = (uint8_t)source[i];
}

int main(void)
{
    uint8_t storage[46] = {0};
    uint8_t *p = storage + 1;
    if (venus_adc_pair(NULL, 44) != -1)
        return 2;
    build(p, 0);
    build(p+22, 1);
    for (unsigned i = 0; i <= 45; ++i)
        if (venus_adc_pair(p, i) != (i == 44 ? 0 : -1))
            return 1;
    if (venus_adc_pair(p, SIZE_MAX) != -1)
        return 3;
    for (unsigned i = 0; i < 44; ++i) {
        uint8_t saved = p[i];
        for (unsigned j = 0; j <= 255; ++j) {
            p[i] = (uint8_t)j;
            if (venus_adc_pair(p, 44) != (j == saved ? 0 : -1))
                return 1;
        }
        p[i] = saved;
    }
    for (unsigned i = 0; i < 4; ++i) {
        build(p, i / 2);
        build(p+22, i % 2);
        if (venus_adc_pair(p, 44) != (i == 1 ? 0 : -1))
            return 1;
    }
    return 0;
}
