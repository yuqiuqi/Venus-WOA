#include <stddef.h>
#include <stdint.h>

int venus_epss_compare(const uint8_t *, size_t, uint32_t, uint32_t, uint32_t);

static void put(uint8_t *out, uint32_t word)
{
    for (unsigned i = 0; i < 4; ++i)
        out[i] = (uint8_t)(word >> (24 - i*8));
}

int main(void)
{
    static const unsigned domain[] = {0,0,0,0,1,1,1,2};
    static const uint32_t address[] = {0x18591000,0x18592000,0x18593000};
    static const uint32_t line[] = {30,31,19};
    static const uint32_t handles[] = {0,1,3,0x12345678,UINT32_MAX-1,UINT32_MAX};
    static const int flagged[] = {1,1,1,1,0,1,1,1};
    uint8_t storage[42] = {0};
    uint8_t *p = storage + 1;
    if (venus_epss_compare(NULL,40,0,3,0) != -1)
        return 1;
    for (unsigned uid = 0; uid < 8; ++uid) {
        unsigned d = domain[uid];
        uint32_t cells[] = {0,uid*256,3,d,4,address[d],4096,0,line[d],4};
        for (unsigned i = 0; i < 10; ++i)
            put(p + i*4, cells[i]);
        for (size_t n = 0; n <= 41; ++n)
            if (n != 40 && venus_epss_compare(p,n,uid,3,0) != -1)
                return 1;
        if (venus_epss_compare(p,SIZE_MAX,uid,3,0) != -1 ||
            venus_epss_compare(p,40,8,3,0) != -1 ||
            venus_epss_compare(p,40,UINT32_MAX,3,0) != -1 ||
            venus_epss_compare(p,40,uid+0x1000000u,3,0) != -1 ||
            venus_epss_compare(p,40,uid^1,3,0) != -1)
            return 1;
        for (size_t i = 0; i < sizeof handles / sizeof handles[0]; ++i) {
            uint32_t h = handles[i];
            put(p+8,h);
            int expect = h && h != UINT32_MAX ? 1 : -1;
            if (venus_epss_compare(p,40,uid,h,0) != expect ||
                venus_epss_compare(p,40,uid,h^1,0) != -1)
                return 2;
        }
        put(p+8,3);
        for (unsigned b = 0; b < 320; ++b) {
            p[b/8] ^= (uint8_t)(1u << (b%8));
            if (venus_epss_compare(p,40,uid,3,0) != -1)
                return 3;
            p[b/8] ^= (uint8_t)(1u << (b%8));
        }
        for (unsigned field = 0; field < 8; ++field) {
            uint32_t word = field * 65536u;
            if (venus_epss_compare(p,40,uid,3,word) != flagged[field] ||
                venus_epss_compare(p,40,uid,3,word | 0xfff8ffffu) != flagged[field])
                return 4;
        }
    }
    /* Keep the last domain's resources and supply the matching but
     * out-of-profile affinity for the first unsupported processor. */
    put(p+4, 8u*256);
    if (venus_epss_compare(p,40,8,3,0) != -1)
        return 1;
    return 0;
}
