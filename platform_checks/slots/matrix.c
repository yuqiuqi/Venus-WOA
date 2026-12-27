#include <stdint.h>
#include <stddef.h>

int venus_slot_map(uint32_t, uint32_t, uint32_t, const uint8_t *, size_t);

static const struct {
    uint32_t slots, count, concurrency;
    unsigned length;
    uint8_t data[29];
    int result;
} cases[] = {
#include "oracle.inc"
};

int main(void)
{
    uint8_t bytes[30];
    if (venus_slot_map(2, 1, 1, NULL, 16) != -1 ||
        venus_slot_map(2, 2, 2, NULL, 28) != -1)
        return 2;
    for (unsigned i = 0; i < sizeof cases / sizeof cases[0]; ++i) {
        for (unsigned j = 0; j < 29; ++j)
            bytes[1+j] = cases[i].data[j];
        if (venus_slot_map(cases[i].slots, cases[i].count, cases[i].concurrency,
                           bytes+1, cases[i].length) != cases[i].result)
            return 1;
        if (cases[i].result >= 0 &&
            venus_slot_map(cases[i].slots, cases[i].count, cases[i].concurrency,
                           bytes+1, SIZE_MAX) != -1)
            return 3;
    }
    return 0;
}
