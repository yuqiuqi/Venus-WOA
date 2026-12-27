#include <stddef.h>
#include <stdint.h>

int venus_amp_pair(const uint8_t *, size_t, uint32_t);

static void put(uint8_t *out, uint32_t value)
{
    for (unsigned i = 0; i < 4; ++i)
        out[i] = (uint8_t)(value >> (24 - i*8));
}

static void fixture(uint8_t *out, unsigned which, uint32_t h)
{
    /* Rows 2 and 3 substitute switch bus resources and crossed GPIO pairs. */
    static const uint32_t rows[][5] = {
        {11010048,353,64,15,44}, {11010048,353,66,42,116},
        {11091968,358,66,42,116}, {11010048,353,66,15,44}
    };
    const uint32_t *r = rows[which];
    uint32_t fields[] = {r[0],16384,0,r[1],4,r[2],h,r[3],0,h,r[4],8};
    for (unsigned i = 0; i < 12; ++i)
        put(out + 4*i, fields[i]);
}

int main(void)
{
    uint8_t buffer[98] = {0};
    uint8_t *p = buffer + 1;
    static const uint32_t handles[] = {0,1,144,0x12345678,UINT32_MAX-1,UINT32_MAX};
    if (venus_amp_pair(NULL,96,144) != -1)
        return 1;
    for (size_t i = 0; i < sizeof handles / sizeof handles[0]; ++i) {
        uint32_t h = handles[i];
        fixture(p,0,h);
        fixture(p+48,1,h);
        for (size_t n = 0; n <= 97; ++n)
            if (n != 96 && venus_amp_pair(p,n,h) != -1)
                return 1;
        if (venus_amp_pair(p,SIZE_MAX,h) != -1)
            return 1;
        if (venus_amp_pair(p,96,h) != (h && h != UINT32_MAX ? 0 : -1) ||
            venus_amp_pair(p,96,h^1u) != -1)
            return 2;
    }
    for (unsigned i = 0; i < 4; ++i) {
        for (unsigned j = 0; j < 4; ++j) {
            fixture(p,i,144);
            fixture(p+48,j,144);
            int expected = i+j == 1 ? (int)i : -1;
            if (venus_amp_pair(p,96,144) != expected)
                return 3;
            if (expected < 0)
                continue;
            for (unsigned bit = 0; bit < 768; ++bit) {
                p[bit/8] ^= (uint8_t)(1u << (bit%8));
                if (venus_amp_pair(p,96,144) != -1)
                    return 4;
                p[bit/8] ^= (uint8_t)(1u << (bit%8));
            }
        }
    }
    return 0;
}
