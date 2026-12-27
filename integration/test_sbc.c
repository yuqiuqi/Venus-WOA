#include "sbc.h"

struct vector {
    uint8_t info[4];
    unsigned pool;
    int bytes;
};

static const struct vector cases[] = {
#include "vectors.inc"
};

int main(void)
{
    const uint8_t a[5] = {0x21, 0x15, 2, 53, 0};
    const uint8_t b[4] = {0x18, 0x15, 18, 18};
    if (venus_sbc(NULL, 4, 53) != -1 || venus_sbc(a, SIZE_MAX, 53) != -1)
        return 1;
    for (size_t n = 0; n <= 5; ++n)
        if (n != 4 && venus_sbc(a, n, 53) != -1)
            return 1;
    if (venus_sbc(a, 4, 53) != 119 || venus_sbc(b, 4, 18) != 44)
        return 2;
    for (size_t i = 0; i < sizeof cases / sizeof cases[0]; ++i) {
        const struct vector *v = &cases[i];
        if (venus_sbc(v->info, 4, v->pool) != v->bytes)
            return 3;
    }
    return 0;
}
