#include <stdint.h>
#include <stddef.h>

int venus_zone_snapshot(const char *, size_t, uint32_t, uint32_t, uint32_t,
                        const uint8_t *, size_t, uint32_t);

static const struct sample {
    uint8_t data[220];
    int zone, expected;
} rows[] = {
#include "oracle.inc"
};

static int test(const uint8_t *data, size_t n, int zone)
{
    if (zone == 38)
        return venus_zone_snapshot("MTP08350",8,0,0,15,data,n,0x10325476);
    return venus_zone_snapshot("QRD08350",8,4,15,0,data,n,0x10325476);
}

int main(void)
{
    uint8_t buf[222] = {0};
    uint8_t *p = buf+1;
    for (unsigned i=0; i<220; ++i)
        p[i] = rows[0].data[i];
    if (test(NULL,220,38) != -1 || test(p,SIZE_MAX,38) != -1)
        return 1;
    for (unsigned i=0; i<=221; ++i)
        if (i != 220 && test(p,i,38) != -1)
            return 1;
    if (test(p,220,38) != 0 || test(p,220,59) != -1 ||
        venus_zone_snapshot("QRD08350",8,2,15,15,p,220,0x10325476) != -2 ||
        venus_zone_snapshot("QRD08350",8,2,0,15,p,220,0x10325476) != -1 ||
        venus_zone_snapshot("MTP08350",8,0,0,15,p,220,0x10325477) != -1)
        return 2;
    for (unsigned i=0; i<5; ++i)
        for (unsigned j=0; j<4; ++j)
            p[44*i+8+j] = 0;
    if (venus_zone_snapshot("MTP08350",8,0,0,15,p,220,0) != -1)
        return 2;
    for (size_t k=0; k<sizeof rows/sizeof rows[0]; ++k) {
        const struct sample *r = rows+k;
        for (unsigned i=0; i<220; ++i)
            p[i] = r->data[i];
        if (test(p,220,r->zone) != r->expected)
            return 3;
        if (k != 0 && k != 172)
            continue;
        for (unsigned i=0; i<220; ++i)
            for (unsigned b=1; b<=128; b*=2) {
                p[i] ^= b;
                int expected = i%44 < 40 ? -1 : 1 << (i/44);
                if (test(p,220,r->zone) != expected)
                    return 4;
                p[i] ^= b;
            }
    }
    return 0;
}
