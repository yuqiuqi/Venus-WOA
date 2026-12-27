#include <stddef.h>
#include <stdint.h>

int venus_satellite_used(const uint8_t *, size_t, uint32_t);

static void put(uint8_t *p, uint32_t v)
{
    for (unsigned i=0; i<4; ++i)
        p[i]=(uint8_t)(v >> (8*i));
}

static const struct {
    uint32_t count;
    uint64_t selected;
    int expected;
} rows[] = {
#include "oracle.inc"
};

int main(void)
{
    static uint8_t storage[2070];
    uint8_t *p = storage + 1;
    const uint32_t version = 0x10203040u;
    for (unsigned i=0; i<2064; ++i)
        p[i]=0xff;
    put(p,2064);
    put(p+4,version);
    put(p+8,0);
    if (venus_satellite_used(NULL,2064,version) != -1 ||
        venus_satellite_used(p,SIZE_MAX,version) != -1)
        return 1;
    for (size_t i=0; i<=2068; ++i)
        if (venus_satellite_used(p,i,version) != (i==2064 ? 0 : -1))
            return 1;
    for (unsigned i=0; i<64; ++i) {
        p[i/8] ^= 1u << (i%8);
        if (venus_satellite_used(p,2064,version) != -1)
            return 2;
        p[i/8] ^= 1u << (i%8);
    }
    put(p+4,0);
    if (venus_satellite_used(p,2064,0) != -1)
        return 2;
    put(p+4,version);
    for (size_t i=0; i<sizeof rows / sizeof rows[0]; ++i) {
        put(p+8,rows[i].count);
        for (unsigned j=0; j<64; ++j)
            put(p+20+j*32, (rows[i].selected >> j & 1) ? (1u << (j%32)) : 0);
        if (venus_satellite_used(p,2064,version) != rows[i].expected)
            return 3;
    }
    return 0;
}
