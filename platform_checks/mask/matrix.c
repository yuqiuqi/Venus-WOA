#include <stddef.h>
#include <stdint.h>

int venus_pm01_support(const uint8_t *, size_t, uint32_t, uint64_t);

static const struct observation {
    uint8_t raw[20];
    size_t capacity;
    uint32_t status;
    uint64_t information;
    int expected;
} rows[] = {
#include "oracle.inc"
};

int main(void)
{
    uint8_t buf[65] = {0};
    uint8_t *p = buf+1;
    p[0] = 'A'; p[1] = 'e'; p[2] = 'o'; p[3] = 'B';
    p[4] = 20; p[8] = 1; p[12] = 2; p[14] = 1; p[16] = 3;
    if (venus_pm01_support(NULL,20,0,20) != -1)
        return 1;
    if (venus_pm01_support(p,20,0,20) != 1 || venus_pm01_support(p,64,0,20) != 1)
        return 2;
    for (size_t i=0; i<sizeof rows / sizeof rows[0]; ++i) {
        const struct observation *r = rows+i;
        for (unsigned j=0; j<20; ++j)
            p[j] = r->raw[j];
        if (venus_pm01_support(p,r->capacity,r->status,r->information) != r->expected)
            return 3;
    }
    return 0;
}
