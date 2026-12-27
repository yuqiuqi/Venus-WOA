#include <stdint.h>
#include "cases.inc"

int venus_ir_observation(uint32_t, uint32_t, uint32_t, uint32_t);

int main(void)
{
    if (venus_ir_observation(0, 1, 0, 4) != -1 ||
        venus_ir_observation(2049, 1, 0, 4) != -1 ||
        venus_ir_observation(UINT32_MAX, 1, 0, 4) != -1 ||
        venus_ir_observation(1, 0, 0, 4) != -1 ||
        venus_ir_observation(1, 3, 0, 4) != -1 ||
        venus_ir_observation(1, UINT32_MAX, 0, 4) != -1 ||
        venus_ir_observation(1, 1, 11, 4) != -1 ||
        venus_ir_observation(1, 1, UINT32_MAX, 4) != -1 ||
        venus_ir_observation(1, 1, 0, 0) != -1 ||
        venus_ir_observation(1, 1, 0, UINT32_MAX) != -1)
        return 1;
    unsigned int n = 0;
    for (uint32_t factor = 1; factor <= 2; ++factor) {
        for (uint32_t mask = 1; mask <= 2047; ++mask, ++n) {
            for (uint32_t i = 0; i < 11; ++i) {
                uint32_t span = divisors[factor - 1][i];
                int expected = cases[n].winner == i ? cases[n].exact : -2;
                if (venus_ir_observation(mask, factor, i, span) != expected)
                    return 2;
                uint32_t wrong = span == 53 ? 52 : span + 1;
                if (venus_ir_observation(mask, factor, i, wrong) != -2)
                    return 3;
            }
        }
    }
    return n == 4094 ? 0 : 4;
}
