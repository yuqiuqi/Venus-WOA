#include <stdint.h>
#include <stddef.h>

int venus_first_irq(const uint64_t *, size_t);

static const struct observation {
    uint64_t words[34];
    int expected;
} rows[] = {
#include "oracle.inc"
};

int main(void)
{
    static const uint64_t v[35] = {
        0,1,0,1,13, 1,0,1,1,129, 1,1,1,12,233, 1,2,1,12,234,
        7,1,198,0,6,0, 0x504d3031,0,3,7,6, 1,0,1,0
    };
    if (venus_first_irq(NULL,34) != -1 || venus_first_irq(v,SIZE_MAX) != -1)
        return 1;
    for (size_t n=0; n<=35; ++n)
        if (n != 34 && venus_first_irq(v,n) != -1)
            return 1;
    if (venus_first_irq(v,34) != 0)
        return 2;
    for (size_t i=0; i<sizeof rows / sizeof rows[0]; ++i)
        if (venus_first_irq(rows[i].words,34) != rows[i].expected)
            return 3;
    return 0;
}
