#include <stddef.h>
#include <stdint.h>

int64_t venus_wait_mask(const uint8_t *, size_t, uint32_t);

static const struct sample {
    uint8_t data[80];
    size_t length;
    uint32_t temp;
    int64_t expected;
} rows[] = {
#include "oracle.inc"
};

int main(void)
{
    static uint8_t storage[662];
    uint8_t *p = storage+1;
    if (venus_wait_mask(NULL,20,0) != -1 || venus_wait_mask(p,SIZE_MAX,0) != -1)
        return 1;
    for (size_t i=0; i<=660; ++i) {
        int64_t want = -1;
        if (i && i <= 640 && i%20 == 0)
            want = (INT64_C(1) << (i/20))-1;
        if (venus_wait_mask(p,i,0) != want)
            return 1;
    }
    for (unsigned i=0; i<32; ++i)
        p[i*20] = 1;
    p[620] = 0;
    if (venus_wait_mask(p,640,0) != INT64_C(2147483648))
        return 2;
    p[624] = 1;
    if (venus_wait_mask(p,640,0) != -1)
        return 2;
    for (size_t i=0; i<sizeof rows / sizeof rows[0]; ++i) {
        const struct sample *r = rows+i;
        if (venus_wait_mask(r->data,r->length,r->temp) != r->expected)
            return 3;
    }
    return 0;
}
