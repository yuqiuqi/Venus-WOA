#include <stddef.h>
#include <stdint.h>

int64_t venus_idle_us(const uint32_t *, size_t, unsigned, unsigned);

static const struct sample {
    uint32_t cells[12];
    size_t count;
    unsigned cluster;
    int64_t minimum, wake;
} rows[] = {
#include "oracle.inc"
};

int main(void)
{
    uint32_t path[13] = {3950,910,1,2,6000,3300,1,1,9500,6000,1,0,0};
    if (venus_idle_us(NULL,8,2,0) != -1 || venus_idle_us(path,SIZE_MAX,2,0) != -1)
        return 1;
    for (unsigned n = 0; n <= 13; ++n)
        if (n != 8 && n != 12 && venus_idle_us(path,n,2,0) != -1)
            return 1;
    if (venus_idle_us(path,8,0,0) != -1 || venus_idle_us(path,12,3,1) != -1 ||
        venus_idle_us(path,8,2,2) != -1 || venus_idle_us(path,12,2,UINT32_MAX) != -1)
        return 1;
    if (venus_idle_us(path,8,2,0) != 6000 || venus_idle_us(path,8,2,1) != 4210 ||
        venus_idle_us(path,12,2,0) != 9500 || venus_idle_us(path,12,2,1) != 10210)
        return 2;
    path[3] = 1;
    if (venus_idle_us(path,12,2,1) != -2)
        return 3;
    for (size_t i = 0; i < sizeof rows / sizeof rows[0]; ++i) {
        const struct sample *r = rows+i;
        if (venus_idle_us(r->cells,r->count,r->cluster,0) != r->minimum ||
            venus_idle_us(r->cells,r->count,r->cluster,1) != r->wake)
            return 4;
    }
    return 0;
}
