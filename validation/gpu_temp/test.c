#include <stdint.h>
#include "cases.inc"

int venus_gpu_coverage(unsigned, int32_t, int32_t, int32_t);

int main(void)
{
    for (unsigned i = 0; i < sizeof rows / sizeof rows[0]; ++i)
        if (venus_gpu_coverage(rows[i].mask, rows[i].a, rows[i].b, rows[i].report)
            != rows[i].expected)
            return 41;
    return 0;
}
