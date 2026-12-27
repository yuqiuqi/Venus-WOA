#include <stdint.h>
#include <stddef.h>

int venus_volume_trace(const uint32_t *, size_t);

static const struct observation {
    uint32_t words[7];
    int expected;
} rows[] = {
#include "oracle.inc"
};

int main(void)
{
    uint32_t sample[8] = {2,250,1,2,8,1,2,0};
    if (venus_volume_trace(NULL,7) != -1 || venus_volume_trace(sample,SIZE_MAX) != -1)
        return 1;
    for (unsigned i=0; i<=8; ++i)
        if (i != 7 && venus_volume_trace(sample,i) != -1)
            return 1;
    if (venus_volume_trace(sample,7) != 1)
        return 2;
    sample[0] = 1;
    if (venus_volume_trace(sample,7) != 0)
        return 3;
    sample[0] = 0;
    if (venus_volume_trace(sample,7) != -1)
        return 3;
    for (size_t i=0; i<sizeof rows / sizeof rows[0]; ++i)
        if (venus_volume_trace(rows[i].words,7) != rows[i].expected)
            return 4;
    return 0;
}
