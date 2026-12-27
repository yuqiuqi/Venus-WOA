#include "battery.h"
#include "expected.inc"

int venus_capacity_consensus(const uint8_t *, size_t, uint64_t, const uint8_t *, size_t);

static int sample(uint8_t *trace, uint8_t *frame, uint32_t raw)
{
    for (unsigned i = 0; i < 4; ++i)
        frame[16+i] = (uint8_t)(raw >> (8*i));
    return venus_capacity_consensus(trace, 3, 999, frame, 24);
}

int main(void)
{
    uint8_t trace[4] = {1,2,4,0};
    uint8_t frame[25] = {10,128,0,0,1,0,0,0,48,0,0,0,4};
    if (venus_capacity_consensus(NULL, 3, 0, frame, 24) != -1 ||
        venus_capacity_consensus(trace, 3, 0, NULL, 24) != -1 ||
        venus_capacity_consensus(trace, 3, 1000, frame, 24) != -1 ||
        venus_capacity_consensus(trace, 3, UINT64_MAX, frame, 24) != -1 ||
        venus_capacity_consensus(trace, SIZE_MAX, 0, frame, 24) != -1 ||
        venus_capacity_consensus(trace, 3, 0, frame, SIZE_MAX) != -1)
        return 1;
    for (size_t i = 0; i <= 4; ++i)
        if (venus_capacity_consensus(trace, i, 0, frame, 24) != (i == 3 ? 0 : -1))
            return 1;
    for (size_t i = 0; i <= 25; ++i)
        if (venus_capacity_consensus(trace, 3, 0, frame, i) != (i == 24 ? 0 : -1))
            return 1;
    for (unsigned i = 0; i < 3; ++i) {
        uint8_t saved = trace[i];
        for (unsigned x = 0; x < 256; ++x) {
            trace[i] = (uint8_t)x;
            if (sample(trace, frame, 7300) != (x == saved ? 73 : -1))
                return 2;
        }
        trace[i] = saved;
    }
    for (unsigned bit = 0; bit < 192; ++bit) {
        if (bit >= 128 && bit < 160)
            continue;
        frame[bit/8] ^= (uint8_t)(1u << (bit%8));
        if (sample(trace, frame, 100) != -1)
            return 2;
        frame[bit/8] ^= (uint8_t)(1u << (bit%8));
    }
    trace[1] = 3;
    frame[12] = 13;
    if (sample(trace, frame, 4200) != -1)
        return 3;
    trace[1] = 2;
    frame[12] = 4;
    for (uint32_t i = 0; i <= UINT16_MAX; ++i)
        if (sample(trace, frame, i) != (i <= 10000 ? expected[i] : -1))
            return 4;
    for (unsigned i = 16; i < 32; ++i)
        if (sample(trace, frame, UINT32_C(1) << i) != -1)
            return 5;
    return sample(trace, frame, UINT32_MAX) == -1 ? 0 : 5;
}
