#include <stdint.h>
#include <stddef.h>

int venus_sleep_stat(const uint8_t *, size_t, unsigned, const uint32_t *,
                     uint32_t, unsigned, unsigned, uint64_t *);

static const struct example {
    uint8_t bytes[96];
    uint32_t rate;
    unsigned index, field;
    uint64_t expected;
} vectors[] = {
#include "oracle.inc"
};

int main(void)
{
    uint8_t buf[98] = {0};
    uint8_t *p = buf+1;
    uint32_t tags[3] = {0x30303041,0x31313142,0x32323243};
    uint64_t out = 37;
    for (unsigned i=0; i<96; ++i)
        p[i] = vectors[0].bytes[i];
    /* Identical bytes, different external evidence. */
    if (venus_sleep_stat(p,96,2,tags,1,0,0,&out) ||
        venus_sleep_stat(p,96,0,tags,1,0,0,&out) ||
        venus_sleep_stat(p,96,1,tags,0,0,0,&out) ||
        venus_sleep_stat(p,96,1,tags,1,3,0,&out) ||
        venus_sleep_stat(p,96,1,tags,1,0,4,&out) ||
        venus_sleep_stat(NULL,96,1,tags,1,0,0,&out) ||
        venus_sleep_stat(p,96,1,NULL,1,0,0,&out) ||
        venus_sleep_stat(p,96,1,tags,1,0,0,NULL) ||
        venus_sleep_stat(p,SIZE_MAX,1,tags,1,0,0,&out) || out != 37)
        return 1;
    for (unsigned n=0; n<=97; ++n)
        if (n != 96 && (venus_sleep_stat(p,n,1,tags,1,0,0,&out) || out != 37))
            return 1;
    for (unsigned j=0; j<3; ++j) {
        uint32_t saved = tags[j];
        for (unsigned bit=0; bit<32; ++bit) {
            tags[j] = saved ^ (1u << bit);
            if (venus_sleep_stat(p,96,1,tags,1,0,0,&out) || out != 37)
                return 2;
        }
        for (unsigned k=0; k<3; ++k) {
            tags[j] = j == k ? 0 : tags[k];
            for (unsigned b=0; b<4; ++b)
                p[32*j+b] = (uint8_t)(tags[j] >> (8*b));
            if (venus_sleep_stat(p,96,1,tags,1,0,0,&out) || out != 37)
                return 3;
        }
        tags[j] = saved;
        for (unsigned b=0; b<4; ++b)
            p[32*j+b] = vectors[0].bytes[32*j+b];
    }
    for (size_t i=0; i<sizeof vectors / sizeof vectors[0]; ++i) {
        const struct example *v = vectors+i;
        for (unsigned j=0; j<96; ++j)
            p[j] = v->bytes[j];
        out = ~v->expected;
        if (venus_sleep_stat(p,96,1,tags,v->rate,v->index,v->field,&out) != 1 ||
            out != v->expected)
            return 4;
    }
    return 0;
}
