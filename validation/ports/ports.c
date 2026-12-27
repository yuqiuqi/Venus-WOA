#include "ports.h"

int venus_port_diff(const uint8_t *prior, size_t prior_n,
                    const uint8_t *event, size_t event_n,
                    const uint8_t *after, size_t after_n,
                    uint32_t ucs, uint32_t cfsa)
{
    if (!prior || !event || !after || prior_n != 32 || event_n != 16 ||
        after_n != 32 || event[0] > 1)
        return -1;

    unsigned selected = event[0];
    int mask = after[0] != 2;
    if (after[1] != (prior[1] | (1u << selected)))
        mask |= 2;
    for (unsigned bank = 0; bank < 2; ++bank) {
        unsigned start = 2 + bank * 15;
        for (unsigned j = 0; j < 7; ++j) {
            uint8_t value = bank == selected ? event[j + 1] : prior[start + j];
            if (after[start + j] != (j == 2 ? 0 : value))
                mask |= 4 << bank;
        }
    }
    if (ucs != 0xa0)
        mask |= 16;
    if (cfsa != (selected ? prior[2] : event[1]))
        mask |= 32;
    return mask;
}
