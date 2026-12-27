#include <stddef.h>
#include <stdint.h>
#include "fixtures.inc"

int venus_hfi_compare(const uint8_t *, size_t);

int main(void)
{
    if (venus_hfi_compare(NULL, 28) != -1 || venus_hfi_compare(sample, SIZE_MAX) != -1)
        return 1;
    for (size_t n = 0; n <= sizeof sample; ++n)
        if (n != 28 && venus_hfi_compare(sample, n) != -1)
            return 2;
    uint8_t space[32];
    for (unsigned start = 0; start < 4; ++start) {
        for (unsigned j = 0; j < 28; ++j)
            space[start+j] = sample[j];
        if (venus_hfi_compare(space+start, 28) != 0)
            return 3;
    }
    for (unsigned i = 0; i < sizeof cases / sizeof cases[0]; ++i)
        if (venus_hfi_compare(cases[i].bytes, 28) != cases[i].result)
            return 4;
    return 0;
}
